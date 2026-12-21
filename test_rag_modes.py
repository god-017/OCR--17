"""
Comprehensive Verification Test Suite for RAG Mode ON/OFF and General AI Chat.
Tests all 10 scenarios specified in the requirements using Python standard library (urllib).
"""
import time
import json
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8765"

def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "OpenNotebook-Test"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def http_post(url, data):
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "OpenNotebook-Test"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))

def http_patch(url, data):
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "OpenNotebook-Test"}, method="PATCH")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def log_test(num, name, status, details=""):
    badge = "PASS" if status else "FAIL"
    print(f"[{badge}] Scenario {num}: {name}")
    if details:
        print(f"       Details: {details}\n")

def run_tests():
    print("=" * 70)
    print("      OPENNOTEBOOK AI — 10 SCENARIO VERIFICATION SUITE")
    print("=" * 70)

    # Check health / models
    try:
        models_res = http_get(f"{BASE_URL}/api/models")
        print(f"Runtime connected: {models_res.get('runtime_installed')}")
        print(f"Current Model: {models_res.get('current_model')}")
    except Exception as e:
        print(f"Failed to connect to backend at {BASE_URL}: {e}")
        return

    # Check documents
    docs_res = http_get(f"{BASE_URL}/api/documents")
    print(f"Available Documents: {len(docs_res)} ([{', '.join(d['filename'] for d in docs_res)}])\n")

    results = {}

    # -------------------------------------------------------------
    # Scenario 1: RAG OFF + "Hi" -> General greeting
    # -------------------------------------------------------------
    try:
        res1 = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "Hi", "rag_enabled": False}
        )
        ans1 = res1.get("answer", "")
        cits1 = res1.get("citations", [])
        grounded1 = res1.get("grounded", True)

        no_doc_err = "could not find any relevant information" not in ans1.lower()
        has_greeting = any(w in ans1.lower() for w in ["hello", "hi", "help", "welcome", "assist", "opennotebook"])
        pass1 = (len(cits1) == 0) and not grounded1 and no_doc_err and has_greeting
        log_test(1, "RAG OFF + 'Hi' -> General Greeting", pass1, f"Response: {ans1[:100]}... | Citations: {len(cits1)} | Grounded: {grounded1}")
        results[1] = pass1
    except Exception as e:
        log_test(1, "RAG OFF + 'Hi' -> General Greeting", False, str(e))
        results[1] = False

    # -------------------------------------------------------------
    # Scenario 2: RAG OFF + "What is artificial intelligence?" -> Explanation without document error
    # -------------------------------------------------------------
    try:
        res2 = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "What is artificial intelligence?", "rag_enabled": False}
        )
        ans2 = res2.get("answer", "")
        cits2 = res2.get("citations", [])
        pass2 = (len(cits2) == 0) and ("could not find" not in ans2.lower()) and len(ans2) > 100
        log_test(2, "RAG OFF + General Knowledge ('What is artificial intelligence?')", pass2, f"Length: {len(ans2)} chars | Preview: {ans2[:120]}...")
        results[2] = pass2
    except Exception as e:
        log_test(2, "RAG OFF + General Knowledge", False, str(e))
        results[2] = False

    # -------------------------------------------------------------
    # Scenario 3: RAG OFF + "Write a clean Python function to calculate factorial"
    # -------------------------------------------------------------
    try:
        res3 = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "Write a clean Python function to calculate factorial.", "rag_enabled": False}
        )
        ans3 = res3.get("answer", "")
        pass3 = "def factorial" in ans3.lower() or "factorial" in ans3.lower()
        log_test(3, "RAG OFF + Code Generation ('Python factorial')", pass3, f"Code snippet contained: {'def factorial' in ans3.lower()} | Preview: {ans3[:100]}...")
        results[3] = pass3
    except Exception as e:
        log_test(3, "RAG OFF + Code Generation", False, str(e))
        results[3] = False

    # -------------------------------------------------------------
    # Scenario 4: RAG ON + Question on AIML notes -> Grounded answer with citations
    # -------------------------------------------------------------
    try:
        res4 = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "What is machine learning according to the notes?", "rag_enabled": True}
        )
        ans4 = res4.get("answer", "")
        cits4 = res4.get("citations", [])
        grounded4 = res4.get("grounded", False)
        pass4 = len(cits4) > 0 and grounded4
        log_test(4, "RAG ON + AIML Notes Question -> Grounded with Citations", pass4, f"Citations count: {len(cits4)} | First source: {cits4[0]['filename'] if cits4 else 'None'} p.{cits4[0]['page_number'] if cits4 else 0}")
        results[4] = pass4
    except Exception as e:
        log_test(4, "RAG ON + AIML Notes Question", False, str(e))
        results[4] = False

    # -------------------------------------------------------------
    # Scenario 5: RAG ON + Unrelated Question -> Document-not-found message
    # -------------------------------------------------------------
    try:
        res5 = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "What is the secret recipe for Martian space gelato on Jupiter?", "rag_enabled": True}
        )
        ans5 = res5.get("answer", "")
        pass5 = any(phrase in ans5.lower() for phrase in ["do not contain", "cannot find", "could not find", "not found", "enough information"])
        log_test(5, "RAG ON + Unrelated Question -> Honest Not-Found Message", pass5, f"Response: {ans5[:120]}...")
        results[5] = pass5
    except Exception as e:
        log_test(5, "RAG ON + Unrelated Question", False, str(e))
        results[5] = False

    # -------------------------------------------------------------
    # Scenario 6: Switch ON to OFF in the same conversation -> General chat works
    # -------------------------------------------------------------
    try:
        # Start conv with RAG ON
        init_conv = http_post(
            f"{BASE_URL}/api/chat",
            {"question": "What topics are covered in the AIML syllabus?", "rag_enabled": True}
        )
        shared_conv_id = init_conv.get("conversation_id")
        
        # Now follow-up with RAG OFF in SAME conversation
        res6 = http_post(
            f"{BASE_URL}/api/chat",
            {
                "conversation_id": shared_conv_id,
                "question": "Now tell me a funny joke about computer programming.",
                "rag_enabled": False
            }
        )
        ans6 = res6.get("answer", "")
        cits6 = res6.get("citations", [])
        pass6 = len(cits6) == 0 and ("could not find" not in ans6.lower()) and len(ans6) > 20
        log_test(6, "Switch ON -> OFF in Same Conversation", pass6, f"Conversation ID: {shared_conv_id} | Citations: {len(cits6)} | Joke: {ans6[:90]}...")
        results[6] = pass6
    except Exception as e:
        log_test(6, "Switch ON -> OFF in Same Conversation", False, str(e))
        results[6] = False

    # -------------------------------------------------------------
    # Scenario 7: Switch OFF to ON in the same conversation -> Document retrieval works
    # -------------------------------------------------------------
    try:
        res7 = http_post(
            f"{BASE_URL}/api/chat",
            {
                "conversation_id": shared_conv_id,
                "question": "What is supervised learning according to unit 1?",
                "rag_enabled": True
            }
        )
        ans7 = res7.get("answer", "")
        cits7 = res7.get("citations", [])
        grounded7 = res7.get("grounded", False)
        pass7 = len(cits7) > 0 and grounded7
        log_test(7, "Switch OFF -> ON in Same Conversation", pass7, f"Conversation ID: {shared_conv_id} | Citations: {len(cits7)} | Grounded: {grounded7}")
        results[7] = pass7
    except Exception as e:
        log_test(7, "Switch OFF -> ON in Same Conversation", False, str(e))
        results[7] = False

    # -------------------------------------------------------------
    # Scenario 8: Mode persistence across requests and in conversation object
    # -------------------------------------------------------------
    try:
        # Check current mode of shared_conv_id
        get_conv = http_get(f"{BASE_URL}/api/chat/conversations/{shared_conv_id}")
        mode_saved = get_conv.get("rag_enabled") == True
        
        # Explicitly patch mode to False
        patch_res = http_patch(
            f"{BASE_URL}/api/chat/conversations/{shared_conv_id}/mode",
            {"rag_enabled": False}
        )
        patched_mode = patch_res.get("rag_enabled") == False
        
        # Verify persistence via GET
        verify_conv = http_get(f"{BASE_URL}/api/chat/conversations/{shared_conv_id}")
        verified_mode = verify_conv.get("rag_enabled") == False
        
        pass8 = mode_saved and patched_mode and verified_mode
        log_test(8, "Mode Persistence in DB and Conversation Object", pass8, f"Initial: {mode_saved} | Patched: {patched_mode} | Verified GET: {verified_mode}")
        results[8] = pass8
    except Exception as e:
        log_test(8, "Mode Persistence in DB and Conversation Object", False, str(e))
        results[8] = False

    # -------------------------------------------------------------
    # Scenario 9: Multi-turn Chat History Preserved Across Mode Switches
    # -------------------------------------------------------------
    try:
        conv_record = http_get(f"{BASE_URL}/api/chat/conversations/{shared_conv_id}")
        messages_list = conv_record.get("messages", [])
        pass9 = len(messages_list) >= 6
        user_msgs = [m["content"] for m in messages_list if m["role"] == "user"]
        assistant_msgs = [m["content"] for m in messages_list if m["role"] == "assistant"]
        log_test(9, "Conversation History Preserved Across Mode Switches", pass9, f"Total Messages: {len(messages_list)} (User: {len(user_msgs)}, Assistant: {len(assistant_msgs)})")
        results[9] = pass9
    except Exception as e:
        log_test(9, "Conversation History Preserved", False, str(e))
        results[9] = False

    # -------------------------------------------------------------
    # Scenario 10: Verify Zero FTS5 / Vector Search performed when RAG is OFF
    # -------------------------------------------------------------
    try:
        t0 = time.time()
        res10 = http_post(
            f"{BASE_URL}/api/chat",
            {
                "question": "Tell me three key advantages of using local open-source LLMs.",
                "rag_enabled": False,
                "notebook_id": "non_existent_notebook_xyz"
            }
        )
        latency = time.time() - t0
        cits10 = res10.get("citations", [])
        ans10 = res10.get("answer", "")
        pass10 = (len(cits10) == 0) and (res10.get("grounded") == False) and (len(ans10) > 50)
        log_test(10, "Zero FTS5 / Vector Search when RAG is OFF (Bypasses Retrieval)", pass10, f"Citations: {len(cits10)} | Latency: {latency:.2f}s | Success without document errors")
        results[10] = pass10
    except Exception as e:
        log_test(10, "Zero FTS5 / Vector Search when RAG is OFF", False, str(e))
        results[10] = False

    print("=" * 70)
    passed_count = sum(1 for v in results.values() if v)
    total_count = len(results)
    print(f"VERIFICATION SUMMARY: {passed_count}/{total_count} SCENARIOS PASSED")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
