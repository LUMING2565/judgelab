import json, os
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from judgelab import db
from judgelab.core import parse_samples, validate_rubrics, make_prompt, judge, agreement
from judgelab.defaults import DEFAULT_RUBRICS

load_dotenv(); db.init()
ROOT = Path(__file__).resolve().parent

def config_value(name, default=''):
    try:
        return str(st.secrets.get(name, os.getenv(name, default)))
    except (FileNotFoundError, OSError):
        return os.getenv(name, default)
st.set_page_config(page_title='JudgeLab', page_icon='⚖️', layout='wide')
st.markdown('<style>.block-container{max-width:1400px;padding-top:2rem} [data-testid="stMetric"]{background:#f5f7fc;padding:16px;border-radius:12px;color:#17233b} [data-testid="stMetric"] *{color:#17233b !important}</style>',unsafe_allow_html=True)

db.seed_version('rubric','默认五维规则',json.dumps(DEFAULT_RUBRICS,ensure_ascii=False,indent=2))
db.seed_version('prompt','默认 Judge Prompt',make_prompt(DEFAULT_RUBRICS))

def versions(kind): return db.query('SELECT * FROM versions WHERE kind=:kind ORDER BY id DESC',{'kind':kind})
def label(v): return f"#{v['id']} · {v['name']} · {v['created_at'][:10]}"
def select_version(kind, title, key=None):
    items=versions(kind)
    return st.selectbox(title,items,format_func=label,key=key)
def sample_select(samples, key): return st.selectbox('选择样本',samples,format_func=lambda x:f"{x['sample_id']} · {x['category']} · {x['question'][:35]}",key=key)
def show_sample(s, blind=False):
    st.markdown('**问题**'); st.write(s['question'])
    st.markdown('**参考答案 / GT**'); st.write(s['reference_answer'])
    st.markdown('**候选回答**'); st.write(s['model_response'])
    st.caption(f"类别：{s['category']} | 来源：{s['source']} | 样本规则备注：{s['rubrics'] or '无'}")
def flatten_runs(runs):
    out=[]
    for run in runs:
        if run['status']!='success': continue
        for d in json.loads(run['result'])['dimensions']:
            out.append({**{k:run[k] for k in ('id','sample_id','rubric_id','prompt_id','provider','model','created_at')},'dimension':d['name'],'judge_score':d['score'],'judge_reason':d['reason'],'error_type':d['error_type'],'judge_unable':d['unable']})
    return pd.DataFrame(out)
def paired(run_rows, humans, samples):
    j=flatten_runs(run_rows)
    if j.empty or not humans: return pd.DataFrame()
    h=pd.DataFrame(humans)
    # Arbitration replaces ordinary reviewers; otherwise compare with one explicitly selected reviewer upstream.
    h=h[(h['unable']==0)&h['score'].notna()].copy()
    if h.empty: return pd.DataFrame()
    h=h.sort_values('id').drop_duplicates(['sample_id','rubric_id','dimension'],keep='last')
    j=j[j.judge_unable==False]
    if j.empty: return pd.DataFrame()
    result=j.merge(h[['sample_id','rubric_id','dimension','score','reviewer','role']],on=['sample_id','rubric_id','dimension'],how='inner')
    if result.empty: return result
    result=result.merge(pd.DataFrame(samples)[['sample_id','category','model_response']],on='sample_id',how='left')
    result['difference']=result['judge_score']-result['score']; return result

pages=['评测工作台','测试数据管理','Rubrics 编辑器','Judge Prompt 管理','自动评分','人工评分','人机一致性分析','Bad Case 分析','评测报告']

def navigate(page_name):
    st.session_state.navigation = page_name

with st.sidebar:
    st.title('⚖️ JudgeLab'); st.caption('LLM-as-a-Judge 评测实验室')
    page=st.radio('导航',pages,key='navigation',label_visibility='collapsed')
    st.divider(); st.caption('本地 SQLite · Demo 数据明确标记')
samples=db.query('SELECT * FROM samples ORDER BY sample_id')
runs=db.query('SELECT * FROM runs ORDER BY id DESC')
humans=db.query('SELECT * FROM human ORDER BY id DESC')

if page=='评测工作台':
    st.title('JudgeLab')
    st.subheader('LLM-as-a-Judge Evaluation & Human Review Platform')
    st.write('面向大语言模型的自动化评测与人工评估平台，支持评分标准管理、Judge Prompt 版本控制、人机评分一致性分析及 Bad Case 归因。')
    st.warning('Mock 模式使用预设的确定性模拟分数，不代表真实模型评测结果。')
    st.info('公开 Demo 的数据由访问者共享，任何访问者均可查看和修改；云端重启或重新部署后数据可能丢失。请勿上传个人信息、敏感或未授权数据。')
    a,b,c,d=st.columns(4)
    a.metric('测试样本',len(samples)); b.metric('自动评分成功',sum(x['status']=='success' for x in runs)); c.metric('API / 解析失败',sum(x['status']=='error' for x in runs)); d.metric('人工评分记录',len(humans))
    st.markdown('### Demo 操作指引')
    st.markdown('1. 在左侧「测试数据管理」载入内置数据。\n2. 查看「Rubrics 编辑器」和「Judge Prompt 管理」。\n3. 在「自动评分」选 Mock 和样本评分。\n4. 在「人工评分」对相同样本、相同规则及维度打分。\n5. 在「人机一致性分析」选择对应版本和评分员。\n6. 在「Bad Case 分析」标注分歧，再从「评测报告」导出 JSON / CSV。')
    st.markdown('### 功能导航')
    nav_columns = st.columns(2)
    for index, destination in enumerate(pages[1:]):
        nav_columns[index % 2].button(
            destination if destination != '评测报告' else '报告导出',
            key=f'home_link_{index}', on_click=navigate, args=(destination,),
            use_container_width=True,
        )
    st.markdown('### 技术架构与评测流程')
    st.markdown('**架构** · GitHub → Streamlit Community Cloud → JudgeLab → 实例内 SQLite')
    st.write('CSV / JSONL → 数据校验 → Rubrics / Prompt → Mock 或兼容 API 评分 → 人工评分 → 一致性分析 → Bad Case → 报告')
    st.caption('Streamlit · Python · Pandas · Plotly · SQLite · SQLAlchemy · Pydantic')
    if runs: st.dataframe(pd.DataFrame(runs)[['id','sample_id','provider','model','status','created_at']],use_container_width=True,hide_index=True)

elif page=='测试数据管理':
    st.title('测试数据管理'); st.caption('CSV / JSONL · sample_id 唯一；同一问题的多个模型回答请使用不同 sample_id。')
    upload=st.file_uploader('导入 CSV 或 JSONL',type=['csv','jsonl'])
    if st.button('载入内置 100 条 Demo 数据'):
        rows,errors=parse_samples((ROOT / 'data' / 'demo_samples.csv').read_bytes(),'csv'); n=db.insert_samples(rows,'Demo（合成）'); st.success(f'新增 {n} 条；跳过 {len(rows)-n} 条已存在 ID。'); st.rerun()
    if upload and st.button('校验并导入'):
        try:
            rows,errors=parse_samples(upload.getvalue(),upload.name.rsplit('.',1)[-1].lower())
            if errors: st.error('文件存在错误，未导入任何行。'); st.code('\n'.join(errors[:30]))
            else:
                n=db.insert_samples(rows,'用户导入'); st.success(f'新增 {n} 条；跳过 {len(rows)-n} 条已存在 ID。'); st.rerun()
        except Exception as e: st.error(f'导入失败：{e}')
    if samples:
        categories=st.multiselect('按类别筛选',sorted({s['category'] for s in samples}))
        term=st.text_input('搜索问题或 ID')
        selected=[s for s in samples if (not categories or s['category'] in categories) and (not term or term.lower() in (s['sample_id']+s['question']).lower())]
        st.dataframe(pd.DataFrame(selected),use_container_width=True,hide_index=True)
        st.download_button('下载当前筛选 CSV',pd.DataFrame(selected).to_csv(index=False).encode('utf-8-sig'),'samples.csv','text/csv')

elif page=='Rubrics 编辑器':
    st.title('Rubrics 编辑器'); st.caption('以 JSON 编辑完整规则，每次保存创建不可变版本；权重供研究记录，当前不计算加权总分。')
    v=select_version('rubric','基于版本'); name=st.text_input('新版本名称',value=v['name'])
    raw=st.text_area('评分规则 JSON',v['content'],height=500)
    if st.button('校验并保存新版本'):
        try:
            if not name.strip(): raise ValueError('版本名称不能为空')
            rules=validate_rubrics(json.loads(raw)); db.save_version('rubric',name.strip(),json.dumps(rules,ensure_ascii=False,indent=2)); st.success('已保存新版本'); st.rerun()
        except Exception as e: st.error(f'保存失败：{e}')

elif page=='Judge Prompt 管理':
    st.title('Judge Prompt 管理'); rv=select_version('rubric','用于生成 Prompt 的规则')
    pv=select_version('prompt','现有 Prompt 版本'); name=st.text_input('新 Prompt 名称',value=pv['name'])
    mode=st.radio('编辑起点',['现有 Prompt','根据选定 Rubrics 生成'],horizontal=True)
    content=st.text_area('Prompt 内容',pv['content'] if mode=='现有 Prompt' else make_prompt(json.loads(rv['content'])),height=400)
    if st.button('保存 Prompt 新版本'):
        if name.strip() and content.strip(): db.save_version('prompt',name.strip(),content); st.success('已保存'); st.rerun()
        else: st.error('名称和内容不能为空')
    st.caption('Prompt 测试：在「自动评分」选择单条样本及该版本；同一页面可比较不同 Prompt 的历史结果。')
    if runs: st.dataframe(pd.DataFrame(runs)[['id','sample_id','rubric_id','prompt_id','provider','model','status','result','error']],use_container_width=True,hide_index=True)

elif page=='自动评分':
    st.title('自动评分'); st.caption('每次调用保留规则、Prompt、Provider 和模型版本；错误独立记录。')
    if not samples: st.info('请先在测试数据管理中导入样本。'); st.stop()
    rv=select_version('rubric','Rubrics 版本'); pv=select_version('prompt','Prompt 版本'); rules=validate_rubrics(json.loads(rv['content']))
    provider=st.radio('Provider',['Mock','OpenAI-compatible API'],horizontal=True)
    if provider=='Mock': st.warning('模拟分数与回答质量无关，不可用于结论。'); model='mock-deterministic-v1'; key=''; base=''
    else:
        base=config_value('OPENAI_BASE_URL','https://api.openai.com/v1'); model=config_value('OPENAI_MODEL'); key=config_value('OPENAI_API_KEY')
        st.caption('API 配置由部署者通过 Streamlit Secrets 或环境变量提供；密钥不会发送至浏览器。')
        if not key or not model: st.info('尚未配置真实 API。可继续使用 Mock 模式。')
        else: st.caption(f'已配置模型：{model}')
        st.warning('调用将发送题目、参考答案、候选回答及规则至所配置的外部服务；请仅使用有权发送的数据。')
    ids=st.multiselect('选择样本（支持批量）',[s['sample_id'] for s in samples],default=[samples[0]['sample_id']])
    if st.button('开始评分',disabled=not ids):
        progress=st.progress(0); ok=fail=0
        for idx,sid in enumerate(ids):
            sample=next(s for s in samples if s['sample_id']==sid)
            try:
                result=judge(sample,rules,pv['content'],provider,key,base,model); db.record_run(sid,rv['id'],pv['id'],provider,model,result=result); ok+=1
            except Exception as e:
                # Avoid persisting response text or URLs that might contain credentials.
                db.record_run(sid,rv['id'],pv['id'],provider,model,error=f'{type(e).__name__}: 调用或结果校验失败'); fail+=1
            progress.progress((idx+1)/len(ids))
        st.success(f'完成：成功 {ok}，失败 {fail}。失败不会记为低分。'); st.rerun()
    if runs: st.dataframe(pd.DataFrame(runs),use_container_width=True,hide_index=True)

elif page=='人工评分':
    st.title('人工评分'); st.caption('盲评页面不显示 Judge 分数和其他人的评分。使用不同评分员名称分别评分；仲裁独立保存。')
    if not samples: st.info('请先导入样本。'); st.stop()
    rv=select_version('rubric','Rubrics 版本'); rules=json.loads(rv['content']); s=sample_select(samples,'human_sample'); show_sample(s,True)
    reviewer=st.text_input('评分员 / 仲裁员标识'); role=st.selectbox('角色',['评分员','仲裁员'])
    dimension=st.selectbox('维度',rules,format_func=lambda r:r['name']); st.write(dimension['definition']); st.json(dimension['levels'],expanded=False)
    unable=st.checkbox('无法判断'); score=st.select_slider('分数',options=list(range(dimension['min'],dimension['max']+1)),disabled=unable); comment=st.text_area('评语')
    if st.button('保存人工评分'):
        if not reviewer.strip(): st.error('请输入评分员标识')
        else:
            db.execute('INSERT INTO human(sample_id,rubric_id,dimension,reviewer,role,score,unable,comment,created_at) VALUES (:s,:r,:d,:u,:role,:score,:unable,:c,:t) ON CONFLICT(sample_id,rubric_id,dimension,reviewer,role) DO UPDATE SET score=excluded.score,unable=excluded.unable,comment=excluded.comment,created_at=excluded.created_at',{'s':s['sample_id'],'r':rv['id'],'d':dimension['name'],'u':reviewer.strip(),'role':role,'score':None if unable else score,'unable':int(unable),'c':comment,'t':db.now()}); st.success('已保存')

elif page in ['人机一致性分析','Bad Case 分析','评测报告']:
    st.title(page)
    if not runs or not humans: st.info('需要先完成自动评分和人工评分。'); st.stop()
    rv=select_version('rubric','Rubrics 版本',key=page+'r'); pv=select_version('prompt','Prompt 版本',key=page+'p')
    providers=sorted({r['provider']+' / '+r['model'] for r in runs})
    provider_model=st.selectbox('Provider / 模型',providers)
    reviewers=sorted({h['role']+' / '+h['reviewer'] for h in humans})
    reviewer=st.selectbox('人工评分来源（仲裁或单个评分员）',reviewers)
    chosenruns=[r for r in runs if r['rubric_id']==rv['id'] and r['prompt_id']==pv['id'] and r['provider']+' / '+r['model']==provider_model]
    # One latest run per sample prevents repeated evaluations being treated as independent observations.
    unique={}
    for r in chosenruns:
        if r['status']=='success' and r['sample_id'] not in unique: unique[r['sample_id']]=r
    h=[x for x in humans if x['role']+' / '+x['reviewer']==reviewer]
    df=paired(list(unique.values()),h,samples)
    if df.empty: st.info('所选版本和评分员没有可用的配对记录。'); st.stop()
    dims=st.multiselect('维度',sorted(df.dimension.unique())); cats=st.multiselect('类别',sorted(df.category.dropna().unique()))
    if dims: df=df[df.dimension.isin(dims)]
    if cats: df=df[df.category.isin(cats)]
    if df.empty: st.info('筛选后无配对数据。'); st.stop()
    if provider_model.startswith('Mock'): st.warning('当前为 Mock 模拟数据，统计量仅用于功能演示，不是模型评测结论。')
    if page=='人机一致性分析':
        st.caption('请按单一维度解读：相关系数衡量关联而非一致性；相邻一致指绝对分差 ≤ 1。')
        stats=[]
        for dim,g in df.groupby('dimension'):
            stats.append({'维度':dim,**agreement(g.judge_score,g.score)})
        st.dataframe(pd.DataFrame(stats),use_container_width=True,hide_index=True)
        st.caption('ICC(A,1)：双向随机效应、绝对一致、单次测量，仅在两个评分者可视为随机抽样且连续等距分数假设合理时解释；Kappa 为未加权类别一致性。样本不足、常数或分母为零显示空值。')
        st.plotly_chart(px.scatter(df,x='score',y='judge_score',color='category',hover_data=['sample_id','dimension'],labels={'score':'人工分数','judge_score':'Judge 分数'}),use_container_width=True)
        st.dataframe(df,use_container_width=True,hide_index=True)
    elif page=='Bad Case 分析':
        threshold=st.number_input('最小绝对分差',min_value=1,value=2)
        bad=df[df.difference.abs()>=threshold]
        st.write(f'发现 {len(bad)} 条维度级分歧'); st.dataframe(bad,use_container_width=True,hide_index=True)
        if not bad.empty:
            i=st.selectbox('选择分歧记录',range(len(bad)),format_func=lambda i:f"{bad.iloc[i]['sample_id']} · {bad.iloc[i]['dimension']} · 分差 {bad.iloc[i]['difference']}")
            row=bad.iloc[i]; old=db.query('SELECT * FROM badcases WHERE run_id=:r AND dimension=:d',{'r':int(row.id),'d':row.dimension})
            cause=st.text_input('归因',old[0]['cause'] if old else ''); suggestion=st.text_area('Rubrics / Prompt 改进建议',old[0]['suggestion'] if old else '')
            if st.button('保存归因'):
                db.execute('INSERT INTO badcases VALUES (:r,:d,:c,:s,:t) ON CONFLICT(run_id,dimension) DO UPDATE SET cause=excluded.cause,suggestion=excluded.suggestion,updated_at=excluded.updated_at',{'r':int(row.id),'d':row.dimension,'c':cause,'s':suggestion,'t':db.now()}); st.success('已保存。请在对应编辑器中根据建议创建新版本。')
    else:
        st.subheader('偏差探索（描述性，非因果结论）')
        st.caption('正分差表示 Judge 相对人工更宽松，负分差表示更严格。长度和类别差异可能受样本组成影响；位置和表达风格偏差需要成对控制实验，当前数据无法自动识别。')
        df['answer_length']=df.model_response.str.len(); df['length_group']=pd.cut(df.answer_length,bins=[-1,50,150,float('inf')],labels=['短 ≤50','中 51–150','长 >150'])
        st.dataframe(df.groupby(['dimension','category'],observed=True).agg(n=('difference','size'),平均分差=('difference','mean'),平均绝对分差=('difference',lambda x:x.abs().mean())).reset_index(),use_container_width=True,hide_index=True)
        st.dataframe(df.groupby(['dimension','length_group'],observed=True).agg(n=('difference','size'),平均分差=('difference','mean')).reset_index(),use_container_width=True,hide_index=True)
        annotations=db.query('SELECT * FROM badcases')
        metrics={dim:agreement(g.judge_score,g.score) for dim,g in df.groupby('dimension')}
        category_summary=df.groupby(['dimension','category'],observed=True).agg(n=('difference','size'),mean_difference=('difference','mean')).reset_index().to_dict(orient='records')
        length_summary=df.groupby(['dimension','length_group'],observed=True).agg(n=('difference','size'),mean_difference=('difference','mean')).reset_index().to_dict(orient='records')
        export={'notice':'描述性统计，不代表因果结论；Mock 仅用于演示。位置及风格偏差需要控制变量实验。','rubric_version':rv,'prompt_version':pv,'provider_model':provider_model,'human_source':reviewer,'agreement_by_dimension':metrics,'category_summary':category_summary,'length_summary':length_summary,'paired_records':df.fillna('').to_dict(orient='records'),'badcase_annotations':annotations}
        st.download_button('导出 JSON 报告',json.dumps(export,ensure_ascii=False,indent=2,default=str),'judgelab_report.json','application/json')
        st.download_button('导出配对数据 CSV',df.to_csv(index=False).encode('utf-8-sig'),'judgelab_pairs.csv','text/csv')
