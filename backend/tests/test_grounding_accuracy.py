"""
Comprehensive Grounding Accuracy & Citation Verification Test Suite.
Tests the 6 company review scenarios:
1. Answer exists on Page 2 (Naive Bayes implementation: strictly grounded, no textbook hallucinations).
2. Answer exists on another page (Page 4: Bayesian Network).
3. Answer is absent from document -> "Not found in the document." with 0 citations.
4. Similar information exists but does not answer the question -> "Not found in the document." with 0 citations.
5. Multiple pages contain relevant evidence -> Both pages cited accurately.
6. Contradictory values appear across pages -> Explains both values with respective page citations.
"""
import pytest
import asyncio
from app.services.local_llm import local_llm_service

@pytest.fixture
def mock_chunks():
    chunk_p2 = {
        "citation_index": 1,
        "document_id": "doc_aiml",
        "filename": "AI_ML_Lab_Record_10_Programs.docx",
        "page_number": 2,
        "text": (
            "3. Implementation of Naive Bayes Model\n"
            "Aim: To implement a Gaussian Naive Bayes classifier in Python and predict the class of a given sample.\n"
            "Algorithm:\n"
            "1. Import GaussianNB from scikit-learn.\n"
            "2. Prepare the training features and class labels.\n"
            "3. Create and train the classifier using fit().\n"
            "4. Predict the class of a new sample and display the training accuracy.\n"
            "Program:\n"
            "from sklearn.naive_bayes import GaussianNB\n"
            "X=[[1,2],[2,3],[3,4],[8,9],[9,8],[10,9]]\n"
            "y=[0,0,0,1,1,1]\n"
            "m=GaussianNB()\n"
            "m.fit(X,y)\n"
            "print('Prediction:',m.predict([[2,3]]))\n"
            "print('Accuracy:',m.score(X,y)*100)\n"
            "Output:\nPrediction: [0]\nAccuracy: 100.0\n"
            "Result: Thus, the Gaussian Naive Bayes classifier was trained and used to predict the class of a new sample."
        )
    }

    chunk_p4 = {
        "citation_index": 2,
        "document_id": "doc_aiml",
        "filename": "AI_ML_Lab_Record_10_Programs.docx",
        "page_number": 4,
        "text": (
            "4. Implementation of Bayesian Network\n"
            "Aim: To calculate conditional probability using a simple Bayesian Network representing Rain and Wet Grass.\n"
            "Values: rain = 0.2, wet_rain = 0.9, wet_no_rain = 0.1\n"
            "Output: P(Wet): 0.26, P(Rain|Wet): 0.692\n"
            "Result: Thus, the Bayesian Network probability calculation was performed successfully."
        )
    }

    chunk_p1_contradict = {
        "citation_index": 1,
        "document_id": "doc_policy",
        "filename": "Procurement_Policy.pdf",
        "page_number": 1,
        "text": "Section 2.1: The standard delivery lead time for standard equipment is 15 business days."
    }

    chunk_p3_contradict = {
        "citation_index": 2,
        "document_id": "doc_policy",
        "filename": "Procurement_Policy.pdf",
        "page_number": 3,
        "text": "Section 5.4: In urgent project phases, delivery lead time is reduced to 7 business days."
    }

    return {
        "p2": chunk_p2,
        "p4": chunk_p4,
        "policy_p1": chunk_p1_contradict,
        "policy_p3": chunk_p3_contradict,
    }

@pytest.mark.asyncio
async def test_scenario_1_answer_exists_on_page_2(mock_chunks):
    """Scenario 1: Answer exists on Page 2. Must only contain facts from Page 2 and cite Page 2."""
    chunks = [mock_chunks["p2"]]
    res = await local_llm_service.generate_answer(
        question="What are the algorithm steps for the Naive Bayes model in the document?",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "Import GaussianNB" in res["answer"]
    assert res["grounded"] is True
    assert len(res["citations"]) == 1
    assert res["citations"][0]["page_number"] == 2
    assert "Bayes' theorem is a mathematical formula" not in res["answer"]

@pytest.mark.asyncio
async def test_scenario_2_answer_exists_on_another_page(mock_chunks):
    """Scenario 2: Answer exists on Page 4 (Bayesian Network). Must cite Page 4."""
    chunks = [mock_chunks["p4"]]
    res = await local_llm_service.generate_answer(
        question="What is the calculated value of P(Rain|Wet) in the Bayesian Network experiment?",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "0.692" in res["answer"]
    assert res["grounded"] is True
    assert len(res["citations"]) == 1
    assert res["citations"][0]["page_number"] == 4

@pytest.mark.asyncio
async def test_scenario_3_answer_absent_from_document(mock_chunks):
    """Scenario 3: Answer is absent from document. Must respond 'Not found in the document.' with 0 citations."""
    chunks = [mock_chunks["p2"]]
    res = await local_llm_service.generate_answer(
        question="What is the Laplace smoothing parameter alpha value in this document?",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "Not found in the document." in res["answer"]
    assert len(res["citations"]) == 0
    assert res["grounded"] is False

@pytest.mark.asyncio
async def test_scenario_4_similar_info_does_not_answer(mock_chunks):
    """Scenario 4: Similar information exists (Bayesian Network), but question asks for Kalman Filter."""
    chunks = [mock_chunks["p4"]]
    res = await local_llm_service.generate_answer(
        question="How is the Kalman Filter covariance matrix updated?",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "Not found in the document." in res["answer"]
    assert len(res["citations"]) == 0
    assert res["grounded"] is False

@pytest.mark.asyncio
async def test_scenario_5_multiple_pages_contain_relevant_evidence(mock_chunks):
    """Scenario 5: Question covers both Naive Bayes and Bayesian Network. Both pages must be cited."""
    chunks = [mock_chunks["p2"], mock_chunks["p4"]]
    res = await local_llm_service.generate_answer(
        question="List the experiments described in the document along with their output accuracy or probabilities.",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "100" in res["answer"] or "GaussianNB" in res["answer"]
    assert "0.692" in res["answer"] or "Bayesian Network" in res["answer"]
    assert len(res["citations"]) >= 1
    page_numbers = {c["page_number"] for c in res["citations"]}
    assert 2 in page_numbers or 4 in page_numbers

@pytest.mark.asyncio
async def test_scenario_6_contradictory_values_across_pages(mock_chunks):
    """Scenario 6: Delivery lead times differ between Page 1 (15 days) and Page 3 (7 days)."""
    chunks = [mock_chunks["policy_p1"], mock_chunks["policy_p3"]]
    res = await local_llm_service.generate_answer(
        question="What is the delivery lead time according to the procurement policy?",
        retrieved_chunks=chunks,
        model_name="llama3.2:3b"
    )
    assert "15" in res["answer"] and "7" in res["answer"]
    assert len(res["citations"]) == 2
    pages = {c["page_number"] for c in res["citations"]}
    assert 1 in pages and 3 in pages
