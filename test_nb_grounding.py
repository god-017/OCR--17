import sys, os, asyncio
sys.path.insert(0, 'backend')
from app.services.local_llm import local_llm_service

chunk_text = """3. Implementation of Naive Bayes Model
Aim: To implement a Gaussian Naive Bayes classifier in Python and predict the class of a given sample.
Algorithm:
1. Import GaussianNB from scikit-learn.
2. Prepare the training features and class labels.
3. Create and train the classifier using fit().
4. Predict the class of a new sample and display the training accuracy.
Program:
from sklearn.naive_bayes import GaussianNB
X=[[1,2],[2,3],[3,4],[8,9],[9,8],[10,9]]
y=[0,0,0,1,1,1]
m=GaussianNB()
m.fit(X,y)
print("Prediction:",m.predict([[2,3]]))
print("Accuracy:",m.score(X,y)*100)
Output:
Prediction: [0]
Accuracy: 100.0
Result: Thus, the Gaussian Naive Bayes classifier was trained and used to predict the class of a new sample."""

chunks = [{
    'citation_index': 1,
    'document_id': 'doc_1',
    'filename': 'AI_ML_Lab_Record_10_Programs.docx',
    'page_number': 2,
    'text': chunk_text
}]

async def test():
    questions = [
        "Explain Naive Bayes based on the document",
        "What is Naive Bayes theoretical definition and mathematical formula?",
        "What code is used for Naive Bayes?"
    ]
    for q in questions:
        print("="*60)
        print(f"QUESTION: {q}")
        res = await local_llm_service.generate_answer(q, chunks, model_name='llama3.2:3b')
        print("ANSWER:\n", res['answer'])
        print("CITATIONS:", res['citations'])

if __name__ == "__main__":
    asyncio.run(test())
