# Server Resource & Hardware Requirements — OpenNotebook AI

## 1. Workload Characteristics

OpenNotebook AI runs **CPU/GPU-intensive local AI workloads** inside company infrastructure:
- **PaddleOCR 3.7.0 (`PP-OCRv6` & `PP-StructureV3`)**: ~1.5–2.2 GB resident RAM when pipelines are warmed; benefits strongly from multi-core AVX2 CPUs (`8–16+ threads`).
- **Ollama (`llama3.2:3b` Q4_K_M ~2.0 GB + `all-minilm` ~46 MB)**: Fits comfortably in 6 GB GPU VRAM (`~3–4 GB` active) or executes on CPU using system RAM (`~4–6 GB` active). Note: Verified host (`Intel i5` / `24 GB RAM` / `RTX 3050 6 GB VRAM`, driver `581.86`) executes `llama3.2:3b` smoothly alongside PaddleOCR CPU.
- **SQLite WAL + File Vault**: Lightweight storage overhead; scale disk primarily by uploaded PDFs/scans (`5–20 MB` per scanned packet) + 30-day compressed backup retention.

Note: Exact throughput latency varies with scanned PDF resolution, table density, concurrency, and disk I/O; do not treat sizing tiers as fixed SLA guarantees without benchmark verification on target hardware.

---

## 2. Deployment Sizing Tiers

### Tier A — Small Company / Department Pilot (1–5 Concurrent Active Users)
- **OS**: Ubuntu Server 22.04/24.04 LTS (recommended) or Windows Server 2022 / Windows 11 Pro running WSL2 Docker Engine.
- **CPU**: 4–8 vCPUs (modern x86_64 with AVX2).
- **RAM**: 16 GB minimum (8 GB allocated to Ollama, 6 GB to FastAPI+PaddleOCR, 2 GB OS overhead).
- **GPU (Optional)**: None required (CPU inference works); NVIDIA GPU with >= 6 GB VRAM accelerates LLM latency significantly.
- **Storage**: 100 GB NVMe SSD (OS + ~15 GB Docker images + AI/OCR model caches + documents + 30-day backups).
- **Max Upload Budget**: Default 100 MB per file.

### Tier B — Medium Company / Procurement Team (5–20 Active Users, Periodic Batch OCR)
- **OS**: Ubuntu Server 22.04/24.04 LTS x86_64 with Docker Engine 24+ & Compose v2+.
- **CPU**: 8–16 Physical Cores (high single-thread + multi-thread throughput for `PP-StructureV3`).
- **RAM**: 32 GB DDR4/DDR5.
- **GPU (Recommended)**: NVIDIA RTX 3060 / L4 / T4 / RTX 4060 (8–16 GB VRAM) using `--profile gpu` (`nvidia-container-toolkit`) so Ollama inference does not compete with CPU PaddleOCR threads.
- **Storage**: 250–500 GB Enterprise SSD (RAID-1 or snapshot-backed) covering Document Vault + thumbnails + backups.

### Tier C — Higher Workload / Multi-Department Enterprise (20+ Users, Heavy Simultaneous OCR + Chat)
- **OS**: Dedicated Linux Host (Ubuntu 24.04 LTS or RHEL 9) + separate high-memory storage volume.
- **CPU**: 16–32 Cores.
- **RAM**: 64 GB+.
- **GPU**: NVIDIA A10 / L40S / RTX 4090 / A4000 (16–24 GB+ VRAM) for `OLLAMA_NUM_PARALLEL=4` without CPU contention.
- **Storage**: 1 TB+ NVMe SSD + scheduled off-host encrypted backup sync (`data/backups/`).
- **Architecture Evolution Note**: When sustained simultaneous write concurrency grows beyond single-node SQLite capacity, plan a staged PostgreSQL + `pgvector` + external worker queue migration (see `docs/PRODUCTION_ARCHITECTURE.md`).
