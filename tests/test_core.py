import json
import pytest
from judgelab.core import parse_samples,validate_rubrics,validate_result,judge,agreement
from judgelab.defaults import DEFAULT_RUBRICS

def test_import_validation_and_duplicate():
    raw='sample_id,question,reference_answer,model_response,category\na,q,r,m,c\na,q,r,m,c\n'.encode()
    rows,errors=parse_samples(raw,'csv')
    assert len(rows)==1 and len(errors)==1
    with pytest.raises(ValueError): parse_samples(b'question\nx\n','csv')

def test_rubric_and_mock_validation():
    rules=validate_rubrics(DEFAULT_RUBRICS)
    result=judge({'sample_id':'a'},rules,'','Mock')
    assert validate_result(result,rules)==result
    assert judge({'sample_id':'a'},rules,'','Mock')==result
    result['dimensions'][0]['score']=999
    with pytest.raises(ValueError): validate_result(result,rules)

def test_agreement_and_missing():
    result=agreement([1,2,3],[1,3,2])
    assert result['n']==3 and result['exact']==pytest.approx(1/3) and result['adjacent']==1
    assert result['mae']==pytest.approx(2/3)
    assert agreement([1],[1])['icc'] is None
    assert agreement([1,1,1],[2,2,2])['pearson'] is None

def test_jsonl():
    s={'sample_id':'1','question':'问题','reference_answer':'答案','model_response':'回答','category':'类别'}
    rows,errors=parse_samples((json.dumps(s,ensure_ascii=False)+'\n').encode(),'jsonl')
    assert len(rows)==1 and not errors
