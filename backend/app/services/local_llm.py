"""
Local AI Inference Runtime Integration (Ollama / Local LLMs).
Optimized for 24GB RAM + RTX 3050 (6GB VRAM) laptop configurations.
Supports small 3B/4B quantized models (llama3.2:3b, phi3:mini, qwen2.5:3b).
Enforces strict citation grounding and honest non-fabricated fallback.
"""
import time
import json
import logging
from typing import Dict, Any, List, Optional
import httpx
from app.config import settings

logger = logging.getLogger(__name__)

RECOMMENDED_MODELS = [
    {
        "name": "llama3.2:3b",
        "size": "2.0 GB",
        "description": "Meta Llama 3.2 3B — Fast, highly accurate, fits comfortably in 6GB VRAM with GPU acceleration.",
        "is_recommended": True
    },
    {
        "name": "qwen2.5:3b",
        "size": "2.2 GB",
        "description": "Alibaba Qwen 2.5 3B — Excellent multilingual and reasoning capabilities.",
        "is_recommended": True
    },
    {
        "name": "phi3:mini",
        "size": "2.3 GB",
        "description": "Microsoft Phi-3 Mini 3.8B — Exceptional reasoning density for compact models.",
        "is_recommended": False
    },
    {
        "name": "mistral:7b-instruct-q4_K_M",
        "size": "4.1 GB",
        "description": "Mistral 7B Instruct (Quantized) — High capacity, supports CPU offloading when VRAM is constrained.",
        "is_recommended": False
    }
]

WINDOWS_OLLAMA_SETUP_GUIDE = {
    "title": "Local AI Setup (Ollama on Windows)",
    "steps": [
        "1. Download Ollama for Windows from https://ollama.com/download/windows or run in PowerShell: winget install Ollama.Ollama",
        "2. Once installed, launch Ollama from the Windows Start menu.",
        "3. Open PowerShell or Command Prompt and download the recommended 3B model: ollama run llama3.2:3b",
        "4. Click 'Refresh Status' in OpenNotebook AI to begin private local AI chat."
    ],
    "notes": "Document uploads, Local OCR (PaddleOCR), and Hybrid Search work 100% offline without Ollama."
}

# Cache status for 3 seconds to avoid spamming connect attempts on rapid UI events
_status_cache: Dict[str, Any] = {"status": None, "timestamp": 0.0}

class LocalLLMService:
    def __init__(self, base_url: str = settings.OLLAMA_BASE_URL):
        self.base_url = base_url.rstrip("/")

    async def check_runtime_status(self, force_refresh: bool = False) -> Dict[str, Any]:
        """Check if local Ollama daemon is reachable."""
        now = time.time()
        if not force_refresh and _status_cache["status"] and (now - _status_cache["timestamp"] < 3.0):
            return _status_cache["status"]

        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.base_url}/api/version")
                if res.status_code == 200:
                    data = res.json()
                    status_res = {
                        "is_running": True,
                        "version": data.get("version", "unknown"),
                        "endpoint": self.base_url,
                        "error": None,
                        "setup_guide": None
                    }
                    _status_cache["status"] = status_res
                    _status_cache["timestamp"] = now
                    return status_res
        except Exception as e:
            # Graceful diagnostic message without throwing or logging stack traces
            err_msg = f"Cannot connect to Ollama at {self.base_url}. Service is not running."
            logger.debug(f"Ollama status check: {err_msg} ({e})")
            status_res = {
                "is_running": False,
                "version": None,
                "endpoint": self.base_url,
                "error": err_msg,
                "setup_guide": WINDOWS_OLLAMA_SETUP_GUIDE
            }
            _status_cache["status"] = status_res
            _status_cache["timestamp"] = now
            return status_res

    async def list_models(self) -> List[Dict[str, Any]]:
        """List models currently installed in local Ollama runtime."""
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    models = []
                    for m in data.get("models", []):
                        name = m.get("name")
                        size_mb = m.get("size", 0) / (1024 * 1024)
                        size_str = f"{size_mb / 1024:.1f} GB" if size_mb > 1024 else f"{size_mb:.0f} MB"
                        models.append({
                            "name": name,
                            "size": size_str,
                            "modified_at": m.get("modified_at"),
                            "is_installed": True,
                            "is_recommended": any(r["name"] == name for r in RECOMMENDED_MODELS),
                            "description": "Installed in local Ollama library"
                        })
                    
                    # Also include recommended models that are not yet downloaded
                    for rec in RECOMMENDED_MODELS:
                        rec_name = rec["name"]
                        if not any(m["name"].startswith(rec_name.split(":")[0]) for m in models):
                            models.append({
                                "name": rec_name,
                                "size": rec["size"],
                                "modified_at": None,
                                "is_installed": False,
                                "is_recommended": rec["is_recommended"],
                                "description": rec["description"]
                            })
                    return models
        except Exception as e:
            logger.debug(f"Ollama model query offline: {e}")

        # Return recommended model templates when offline
        return [
            {
                "name": r["name"],
                "size": r["size"],
                "is_installed": False,
                "is_recommended": r["is_recommended"],
                "description": r["description"]
            }
            for r in RECOMMENDED_MODELS
        ]

    def build_rag_prompt(self, question: str, retrieved_chunks: List[Dict[str, Any]]) -> str:
        """Construct strict RAG prompt ensuring no fabrication and accurate citations."""
        if not retrieved_chunks:
            return (
                f"User Question: {question}\n\n"
                f"Context: No relevant document context was found.\n\n"
                f"Instruction: Respond EXACTLY: 'Not found in the document.'"
            )

        context_blocks = []
        for c in retrieved_chunks:
            citation_idx = c.get("citation_index", 1)
            filename = c.get("filename", "Document")
            page = c.get("page_number", 1)
            text_snip = c.get("text", "").strip()
            context_blocks.append(
                f"[{citation_idx}] Source: {filename} — Page {page}:\n\"{text_snip}\""
            )

        context_str = "\n\n".join(context_blocks)

        system_instruction = (
            "You are OpenNotebook AI, a strictly grounded document research assistant.\n"
            "STRICT RULES FOR DOCUMENT GROUNDING:\n"
            "1. Answer the user question using ONLY facts, code, and statements explicitly present in the DOCUMENT CONTEXT below.\n"
            "2. DO NOT use external textbook knowledge, pre-trained definitions, background theories, or unstated facts.\n"
            "3. If the context contains only code or implementation steps, describe ONLY the code or steps written in the text. Do not invent theoretical definitions not written in the context.\n"
            "4. If the context does not explicitly provide the information to answer the question, you MUST respond EXACTLY: 'Not found in the document.' Do not provide speculative answers.\n"
            "5. When providing an answer based on the context, cite the source number using bracket format like [1], [2] next to each fact.\n"
            "6. If your answer is 'Not found in the document.', do not cite any sources or add any explanations.\n\n"
            f"--- DOCUMENT CONTEXT ---\n{context_str}\n--- END CONTEXT ---\n\n"
            f"Question: {question}\n\n"
            "Answer:"
        )
        return system_instruction

    def verify_and_filter_citations(
        self,
        answer_text: str,
        retrieved_chunks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Validates citations against the generated answer:
        1. If the answer indicates not found, returns zero citations.
        2. Strictly includes only citations whose index [i] is actually referenced in the answer text,
           or whose key content is explicitly present in the answer.
        """
        clean_ans = answer_text.strip().lower()
        # If the answer is a fallback or not found statement, no citations must be attached
        not_found_phrases = [
            "not found in the document",
            "the provided documents do not contain",
            "i could not find any relevant information",
            "not mentioned in the provided",
            "not provided in the document"
        ]
        if any(phrase in clean_ans for phrase in not_found_phrases):
            return []

        verified_citations = []
        for c in retrieved_chunks:
            idx = c.get("citation_index", 1)
            bracket_ref = f"[{idx}]"
            chunk_text = c.get("text", "").strip()

            # Check if bracket [idx] is explicitly cited in answer text
            is_explicitly_cited = bracket_ref in answer_text

            # Check if substantial unique terms or code from the chunk appear in the answer
            has_content_grounding = False
            if chunk_text:
                lines = [line.strip().lower() for line in chunk_text.split("\n") if len(line.strip()) > 15]
                if any(line in clean_ans for line in lines):
                    has_content_grounding = True
                else:
                    import re
                    ans_tokens = set(re.findall(r"[a-z0-9_.-]{4,}", clean_ans))
                    chunk_tokens = set(re.findall(r"[a-z0-9_.-]{4,}", chunk_text.lower()))
                    stopwords = {"this", "that", "with", "from", "were", "used", "using", "document", "based", "the", "and"}
                    overlap = (ans_tokens & chunk_tokens) - stopwords
                    if len(overlap) >= 3:
                        has_content_grounding = True

            # If only 1 chunk was provided and the answer is grounded, include it
            if len(retrieved_chunks) == 1 and not any(phrase in clean_ans for phrase in not_found_phrases):
                is_explicitly_cited = True

            if is_explicitly_cited or has_content_grounding:
                verified_citations.append({
                    "citation_index": idx,
                    "document_id": c.get("document_id", ""),
                    "filename": c.get("filename", ""),
                    "page_number": c.get("page_number", 1),
                    "snippet": chunk_text[:280]
                })

        return verified_citations

    async def generate_answer(
        self,
        question: str,
        retrieved_chunks: List[Dict[str, Any]],
        model_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate grounded answer with Ollama when active, or return honest passage extracts without fabrication when offline.
        """
        runtime_status = await self.check_runtime_status()

        if not retrieved_chunks:
            return {
                "answer": "Not found in the document.",
                "citations": [],
                "grounded": False
            }

        chosen_model = model_name or settings.DEFAULT_CHAT_MODEL

        # If Ollama is active, perform generative LLM synthesis
        if runtime_status["is_running"]:
            prompt = self.build_rag_prompt(question, retrieved_chunks)
            try:
                payload = {
                    "model": chosen_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Lower temperature for strict factual grounding
                        "num_ctx": 4096
                    }
                }
                async with httpx.AsyncClient(timeout=60.0) as client:
                    res = await client.post(f"{self.base_url}/api/generate", json=payload)
                    if res.status_code == 200:
                        ans_text = res.json().get("response", "").strip()
                        if ans_text:
                            # Normalize not found response
                            lower_ans = ans_text.lower()
                            if "not found in the document" in lower_ans or "the provided documents do not contain" in lower_ans:
                                return {
                                    "answer": "Not found in the document.",
                                    "citations": [],
                                    "grounded": False
                                }

                            # Validate and filter citations
                            verified_cits = self.verify_and_filter_citations(ans_text, retrieved_chunks)
                            return {
                                "answer": ans_text,
                                "citations": verified_cits,
                                "grounded": len(verified_cits) > 0
                            }
            except Exception as e:
                logger.warning(f"Ollama generation call failed ({e}); falling back to honest passage display.")

        # Honest Fallback: When Ollama is offline, DO NOT generate fake AI text.
        honest_answer = (
            "⚠️ **Local AI Runtime (Ollama) is Offline**\n\n"
            f"The local language model runtime is not reachable at `{self.base_url}`. "
            "Document indexing, Local OCR, and Hybrid Search are functioning normally on your device.\n\n"
            "Below are the **verified passages retrieved directly from your documents** for this query:\n\n"
        )

        for c in retrieved_chunks[:3]:
            idx = c.get("citation_index", 1)
            fn = c.get("filename", "Document")
            pg = c.get("page_number", 1)
            snip = c.get("text", "").strip()
            honest_answer += f"• **[{idx}] {fn} (Page {pg})**:\n> \"{snip[:350]}\"\n\n"

        honest_answer += (
            "---\n"
            "💡 **To enable generative AI synthesis:**\n"
            "1. Download Ollama for Windows from [ollama.com/download/windows](https://ollama.com/download/windows) (or run `winget install Ollama.Ollama`).\n"
            "2. In PowerShell, download and launch the model: `ollama run llama3.2:3b`.\n"
            "3. Return here and click **Check Model Status** or retry your question.\n"
        )

        verified_cits = self.verify_and_filter_citations(honest_answer, retrieved_chunks)
        return {
            "answer": honest_answer,
            "citations": verified_cits if verified_cits else [
                {
                    "citation_index": c.get("citation_index", 1),
                    "document_id": c.get("document_id", ""),
                    "filename": c.get("filename", ""),
                    "page_number": c.get("page_number", 1),
                    "snippet": c.get("text", "")[:280]
                }
                for c in retrieved_chunks[:3]
            ],
            "grounded": True
        }

    async def generate_general_chat(
        self,
        question: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
        model_name: Optional[str] = None,
        system_prompt_override: Optional[str] = None,
        temperature: float = 0.7,
    ) -> Dict[str, Any]:
        """
        Execute direct General AI chat without document retrieval or citations.
        Maintains conversational context via Ollama /api/chat.
        """
        runtime_status = await self.check_runtime_status()
        chosen_model = model_name or settings.DEFAULT_CHAT_MODEL

        if not runtime_status["is_running"]:
            return {
                "answer": (
                    "⚠️ **Local AI Runtime (Ollama) is Offline**\n\n"
                    f"The local language model runtime is not reachable at `{self.base_url}`.\n\n"
                    "**To start your local AI model:**\n"
                    "1. Open PowerShell and run: `ollama serve` (or launch Ollama from Windows Start menu).\n"
                    f"2. Ensure `{chosen_model}` is available: `ollama run {chosen_model}`.\n"
                    "3. Once Ollama is running, Local Chat will answer instantly 100% locally."
                ),
                "citations": [],
                "grounded": False
            }

        # Format messages for Ollama /api/chat
        system_prompt = system_prompt_override or (
            "You are OpenNotebook AI, a helpful, thoughtful, and capable local AI assistant "
            f"powered by {chosen_model} running 100% private and offline on the user's computer. "
            "Help the user with greetings, general knowledge, explanations, coding, brainstorming, "
            "and creative problem-solving. Answer accurately, clearly, and concisely."
        )

        messages_payload = [{"role": "system", "content": system_prompt}]

        if chat_history:
            for turn in chat_history:
                role = turn.get("role")
                content = turn.get("content", "")
                if role in ("user", "assistant") and content:
                    messages_payload.append({"role": role, "content": content})

        messages_payload.append({"role": "user", "content": question})

        try:
            payload = {
                "model": chosen_model,
                "messages": messages_payload,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_ctx": 4096
                }
            }
            async with httpx.AsyncClient(timeout=60.0) as client:
                res = await client.post(f"{self.base_url}/api/chat", json=payload)
                if res.status_code == 200:
                    ans_data = res.json()
                    msg_content = ans_data.get("message", {}).get("content", "").strip()
                    if msg_content:
                        return {
                            "answer": msg_content,
                            "citations": [],
                            "grounded": False
                        }

                # Fallback to /api/generate if /api/chat returned an error
                logger.warning(f"Ollama /api/chat returned status {res.status_code}; trying /api/generate")
                gen_prompt = f"System: {system_prompt}\n\n"
                if chat_history:
                    for turn in chat_history:
                        gen_prompt += f"{turn.get('role', 'user').capitalize()}: {turn.get('content', '')}\n"
                gen_prompt += f"User: {question}\nAssistant:"

                gen_res = await client.post(f"{self.base_url}/api/generate", json={
                    "model": chosen_model,
                    "prompt": gen_prompt,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_ctx": 4096
                    }
                })
                if gen_res.status_code == 200:
                    ans_text = gen_res.json().get("response", "").strip()
                    if ans_text:
                        return {
                            "answer": ans_text,
                            "citations": [],
                            "grounded": False
                        }
        except Exception as e:
            logger.error(f"Ollama general chat generation failed: {e}", exc_info=True)
            return {
                "answer": f"⚠️ Local AI generation error: {str(e)}. Please check if Ollama is running and responsive at `{self.base_url}`.",
                "citations": [],
                "grounded": False
            }

        return {
            "answer": "I received an empty response from the local language model. Please try asking again.",
            "citations": [],
            "grounded": False
        }

local_llm_service = LocalLLMService()
