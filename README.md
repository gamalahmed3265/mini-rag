# Mini-RAG — Production-Ready Document Ingestion & Chunking Backend

![Python](https://img.shields.io/badge/Python-3.9%20%7C%203.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.128.8-009688?logo=fastapi&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-7.0%20%28Motor%20Async%29-47A248?logo=mongodb&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-0.3.x-1C3C3C)
![Docker](https://img.shields.io/badge/Docker-Production%20Ready-2496ED?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-Reverse%20Proxy-009639?logo=nginx&logoColor=white)

> **[English Documentation](#english-documentation)** | **[التوثيق بالعربية](#التوثيق-بالعربية)**

---

<a id="english-documentation"></a>

## English Documentation

### 1. Overview

**Mini-RAG** is a modular, asynchronous backend service engineered for **Retrieval-Augmented Generation (RAG)** pipelines. Rather than coupling ingestion logic inside monolithic scripts or notebooks, Mini-RAG implements a clean **Layered Architecture (Routers → Controllers → Repository Models → Storage Providers)** built on **FastAPI** and **Motor (Async MongoDB)**.

#### Key Engineering Highlights
- **End-to-End Non-Blocking I/O:** Uses `aiofiles` for chunked multipart file streaming and `motor` for asynchronous MongoDB operations and batched `bulk_write` inserts.
- **Multi-Project Isolation:** Every uploaded document (`Asset`) and extracted text segment (`DataChunk`) is scoped to an isolated `project_id` on disk and indexed in MongoDB.
- **Configurable Document Processing:** Supports `.txt` and `.pdf` (`PyMuPDF`) ingestion with configurable `chunk_size`, `overlap_size`, selective single-file processing, or full-project re-indexing (`do_reset`).
- **Extensible Provider Layer:** Designed with abstract interfaces (`LLMInterface`) under `stores/llm` to decouple LLM generation and embedding providers from core business controllers.
- **Production Hardened Deployment:** Multi-stage non-root Docker build, Gunicorn + Uvicorn ASGI worker management, Nginx reverse proxy, container health checks, resource limits, and localhost-bound database ports.

---

### 2. System Architecture

```mermaid
flowchart LR
    Client["Client / API Consumer"]

    subgraph Edge["Edge Layer"]
        Nginx["Nginx Reverse Proxy (:80)"]
    end

    subgraph App["FastAPI Application (Gunicorn + Uvicorn Workers)"]
        Lifespan["App Lifespan Manager"]
        Config["Pydantic Settings (.env)"]

        subgraph Routers["API Routers"]
            BaseRouter["Base Router (/api/v1)"]
            DataRouter["Data Router (/api/v1/data)"]
        end

        subgraph Controllers["Business Controllers"]
            DataCtrl["DataController (Validation & Paths)"]
            ProjCtrl["ProjectController (Workspace Dirs)"]
            ProcCtrl["ProceessController (Loaders & Splitters)"]
        end

        subgraph Repositories["Async Repository Models"]
            ProjModel["ProjectModel"]
            AssetModel["AssetModel"]
            ChunkModel["ChunkModel"]
        end

        subgraph Stores["AI & Provider Abstractions"]
            LLMStore["LLMInterface (Generation / Embeddings)"]
        end
    end

    subgraph Persistence["Persistence Layer"]
        Mongo[("MongoDB 7 (projects, assets, chunks)")]
        Disk[("Volume Storage (/app/assets/files)")]
    end

    Client --> Nginx --> BaseRouter
    Nginx --> DataRouter
    Lifespan --> Mongo
    Config -.-> BaseRouter
    Config -.-> DataCtrl

    DataRouter --> DataCtrl
    DataRouter --> ProcCtrl
    DataCtrl --> ProjCtrl

    DataRouter --> ProjModel
    DataRouter --> AssetModel
    DataRouter --> ChunkModel

    DataRouter --> Disk
    ProcCtrl --> Disk

    ProjModel --> Mongo
    AssetModel --> Mongo
    ChunkModel --> Mongo
```

---

### 3. Ingestion & Chunking Pipeline Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as Data Router (/api/v1/data)
    participant Ctrl as Data & Process Controllers
    participant FS as Disk Storage (assets/files)
    participant DB as MongoDB (Motor Async)

    rect rgb(235, 245, 255)
        Note over Client,DB: Phase 1 - File Upload (POST /api/v1/data/upload/{project_id})
        Client->>API: Multipart file upload (.txt / .pdf)
        API->>DB: Get or create Project record & ensure indexes
        API->>Ctrl: Validate MIME type & max size (FILE_MAX_SIZE)
        Ctrl-->>API: Validation result + unique sanitized file_id
        API->>FS: Stream file chunks asynchronously (aiofiles)
        API->>DB: Insert Asset metadata record
        API-->>Client: 200 OK (file_upload_success, asset_id)
    end

    rect rgb(240, 255, 240)
        Note over Client,DB: Phase 2 - Document Chunking (POST /api/v1/data/process/{project_id})
        Client->>API: Process request (file_id, chunk_size, overlap_size, do_reset)
        API->>DB: Resolve target Asset(s) for project_id
        opt do_reset == 1
            API->>DB: Delete existing chunks for project_id
        end
        loop For each target Asset
            API->>Ctrl: Load document (TextLoader / PyMuPDFLoader)
            Ctrl->>FS: Read raw file from project folder
            Ctrl-->>API: Extracted pages + metadata
            API->>Ctrl: Split via RecursiveCharacterTextSplitter
            Ctrl-->>API: Overlapping text chunks
            API->>DB: Batch insert chunks (bulk_write InsertOne, batch_size=100)
        end
        API-->>Client: 200 OK (processing_success, inserted_chunks, processed_files)
    end
```

---

### 4. Database Schema (MongoDB Collections & Indexes)

```mermaid
erDiagram
    PROJECTS ||--o{ ASSETS : "has_assets"
    PROJECTS ||--o{ CHUNKS : "owns_chunks"
    ASSETS ||--o{ CHUNKS : "source_of"

    PROJECTS {
        ObjectId _id PK
        string project_id UK "Indexed unique (alphanumeric)"
    }

    ASSETS {
        ObjectId _id PK
        ObjectId asset_project_id FK "Indexed"
        string asset_type "e.g. file"
        string asset_name "Unique per project"
        int asset_size "Size in bytes"
        dict asset_config "Optional config"
        datetime asset_push_at "UTC timestamp"
    }

    CHUNKS {
        ObjectId _id PK
        ObjectId chunk_project_id FK "Indexed"
        ObjectId chunk_asset_id FK
        string chunk_text "Extracted text segment"
        dict chunk_metadata "Source path & page metadata"
        int chunk_order "1-based sequence order"
    }
```

---

### 5. Project Structure

```text
mini-RAG-App/
├── docker/
│   ├── Dockerfile              # Multi-stage, non-root Python 3.11 production image
│   ├── docker-compose.yml      # Production stack: Nginx + FastAPI + MongoDB 7
│   ├── .env.example            # Production environment template
│   └── nginx/
│       └── default.conf        # Hardened Nginx reverse proxy configuration
├── src/
│   ├── main.py                 # FastAPI entrypoint & async MongoDB lifespan
│   ├── requirements.txt        # Pinned cross-platform production dependencies
│   ├── .env.example            # Local development environment template
│   ├── .dockerignore           # Excludes secrets, caches & local uploads from builds
│   ├── assets/files/           # Per-project uploaded document storage
│   ├── controllers/
│   │   ├── BaseController.py   # Shared settings, paths & random key generator
│   │   ├── DataController.py   # MIME/size validation & filename sanitization
│   │   ├── ProjectController.py# Project directory provisioning
│   │   └── ProceessController.py# TXT/PDF loading & RecursiveCharacterTextSplitter
│   ├── helpers/
│   │   └── config.py           # Typed Pydantic BaseSettings loader
│   ├── models/
│   │   ├── BaseDataModel.py    # Base MongoDB repository class
│   │   ├── ProjectModel.py     # Project CRUD, pagination & index creation
│   │   ├── AssetModel.py       # Asset persistence & project asset queries
│   │   ├── ChunkModel.py       # Batched bulk_write chunk insertion & reset
│   │   ├── db_schemes/         # Pydantic schemas (Project, Asset, DataChunk)
│   │   └── enums/              # Domain enums (Response, Database, Processing, AssetType)
│   ├── routers/
│   │   ├── base.py             # Health & app metadata endpoint (/api/v1/)
│   │   ├── data.py             # File upload & chunking endpoints (/api/v1/data/*)
│   │   └── schemes/data.py     # Request payload validation models
│   └── stores/
│       └── llm/
│           └── LLMInterface.py # Abstract interface for LLM providers
└── README.md
```

---

### 6. API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/` | Health check returning `app_name` and `app_verstion`. |
| `POST` | `/api/v1/data/upload/{project_id}` | Validates and streams a `.txt` or `.pdf` file into project storage and records an `Asset`. |
| `POST` | `/api/v1/data/process/{project_id}` | Parses and splits one or all project files into overlapping chunks and bulk-inserts them into MongoDB. |

#### Example: Upload Document
```bash
curl -X POST "http://localhost:8000/api/v1/data/upload/project1" \
  -F "file=@sample.pdf;type=application/pdf"
```

#### Example: Process & Chunk Project Documents
```bash
curl -X POST "http://localhost:8000/api/v1/data/process/project1" \
  -H "Content-Type: application/json" \
  -d '{
    "file_id": null,
    "chunk_size": 500,
    "overlap_size": 50,
    "do_reset": 1
  }'
```
> **Note:** Set `"file_id": null` to process **all** uploaded files in `project_id`, or pass a specific `asset_name` (e.g. `"xrcpght1igq9_sample.pdf"`) to process a single file.

---

### 7. Getting Started

#### Option A: Production Deployment (Docker Compose)

1. **Configure environment variables:**
   ```bash
   cd docker
   cp .env.example .env
   ```
   Edit `docker/.env` and set a strong `MONGO_INITDB_ROOT_PASSWORD` (and `OPEN_API_KEY` when needed).

2. **Build and launch the stack:**
   ```bash
   docker compose up -d --build
   ```

3. **Verify service health:**
   ```bash
   docker compose ps
   curl http://localhost/api/v1/
   ```
   - **Swagger UI (via Nginx):** `http://localhost/docs`
   - **Direct FastAPI (localhost-only):** `http://127.0.0.1:8000/docs`

#### Option B: Local Development (Conda / Virtualenv)

1. **Create and activate environment:**
   ```bash
   conda create -n fastapi-env python=3.11 -y
   conda activate fastapi-env
   ```

2. **Install dependencies:**
   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r src/requirements.txt
   ```

3. **Configure local `.env` & start MongoDB:**
   ```bash
   cd src
   cp .env.example .env
   ```

4. **Run Uvicorn with live reload:**
   ```bash
   python -m uvicorn main:app --reload
   ```
   Open `http://127.0.0.1:8000/docs` to test endpoints interactively.

---

<a id="التوثيق-بالعربية"></a>

<div dir="rtl">

## التوثيق بالعربية

### 1. نظرة عامة على المشروع

مشروع **Mini-RAG** هو نظام خلفي (**Backend API**) معياري وغير متزامن بالكامل (**Asynchronous**)، مصمم ليكون النواة الهندسية لأنظمة **الاسترجاع المعزز بالتوليد (Retrieval-Augmented Generation - RAG)**. بدلاً من كتابة منطق معالجة الملفات داخل سكربتات متشابكة أو دفاتر Jupyter، يعتمد المشروع على **معمارية طبقية نظيفة (Clean Layered Architecture)** تفصل بين نقاط النهاية (`Routers`)، ومنطق الأعمال (`Controllers`)، وطبقة المستودعات والتعامل مع قاعدة البيانات (`Models / Repositories`)، ومزودي نماذج الذكاء الاصطناعي (`Stores`).

#### أبرز المميزات الهندسية
- **عمليات غير متزامنة بالكامل (Async I/O):** قراءة وكتابة الملفات بنظام التدفق (`Streaming`) عبر `aiofiles`، والتعامل غير المتزامن مع قاعدة بيانات MongoDB عبر مكتبة `Motor` مع الإدخال المجمّع عالي الكفاءة (`bulk_write`).
- **عزل كامل بين المشاريع (Multi-Project Isolation):** يتم عزل ملفات وبيانات كل مشروع عبر معرّف مستقل (`project_id`) سواء على مستوى مجلدات التخزين أو الفهارس (`Indexes`) داخل MongoDB.
- **معالجة وتقطيع ذكي للمستندات:** دعم ملفات النصوص (`.txt`) وملفات (`.pdf`) عبر `PyMuPDF`، مع التحكم الكامل في حجم القطعة النصية (`chunk_size`) ونسبة التداخل (`overlap_size`) وإمكانية إعادة تهيئة القطع السابقة (`do_reset`).
- **قابلية التوسع لمزودي الذكاء الاصطناعي:** وجود طبقة تجريد (`LLMInterface`) جاهزة لربط مختلف مزودي نماذج التوليد والتضمين (`Embeddings`) دون تعديل منطق الأعمال الأساسي.
- **جاهزية كاملة لبيئة الإنتاج (Production-Ready):** حاويات Docker متعددة المراحل (`Multi-Stage Build`) تعمل بمستخدم غير جذري (`Non-Root User`)، مع خادم `Gunicorn + Uvicorn Workers`، وخادم عكسي `Nginx`، وفحوصات صحة تلقائية (`Healthchecks`).

---

### 2. مخطط المعمارية العام للنظام

</div>

```mermaid
flowchart TD
    User["العميل / المستهلك (Client)"]

    subgraph ProxyLayer["طبقة البوابة العكسية (Edge Layer)"]
        NginxAR["خادم Nginx العكسي (:80)"]
    end

    subgraph AppLayer["تطبيق FastAPI (Gunicorn + Uvicorn Workers)"]
        RoutersAR["طبقة التوجيه (Routers: base, data)"]
        ControllersAR["طبقة المتحكمات (Data, Project, Process Controllers)"]
        ModelsAR["طبقة المستودعات (Project, Asset, Chunk Models)"]
        StoresAR["طبقة مزودي النماذج (LLMInterface)"]
    end

    subgraph StorageLayer["طبقة التخزين الدائم (Persistence Layer)"]
        MongoAR[("قاعدة بيانات MongoDB 7")]
        FilesAR[("تخزين الملفات (assets/files)")]
    end

    User --> NginxAR --> RoutersAR
    RoutersAR --> ControllersAR
    RoutersAR --> ModelsAR
    ControllersAR --> FilesAR
    RoutersAR --> FilesAR
    ModelsAR --> MongoAR
```

<div dir="rtl">

---

### 3. مخطط تسلسل عمليات الرفع والتقطيع (Workflow)

</div>

```mermaid
sequenceDiagram
    autonumber
    actor User as العميل
    participant Router as موجه البيانات (Data Router)
    participant Ctrl as المتحكمات (Controllers)
    participant Disk as نظام الملفات (Disk)
    participant Mongo as قاعدة البيانات (MongoDB)

    rect rgb(235, 245, 255)
        Note over User,Mongo: المرحلة الأولى - رفع المستند (POST /api/v1/data/upload/{project_id})
        User->>Router: إرسال ملف (.txt أو .pdf)
        Router->>Mongo: جلب المشروع أو إنشاؤه مع بناء الفهارس
        Router->>Ctrl: التحقق من نوع الملف وحجمه وتوليد اسم فريد آمن
        Ctrl-->>Router: نتيجة التحقق ومسار الحفظ
        Router->>Disk: كتابة الملف على دفعات غير متزامنة (aiofiles)
        Router->>Mongo: حفظ بيانات الملف في مجموعة (assets)
        Router-->>User: نجاح الرفع (file_upload_success)
    end

    rect rgb(240, 255, 240)
        Note over User,Mongo: المرحلة الثانية - المعالجة والتقطيع (POST /api/v1/data/process/{project_id})
        User->>Router: طلب المعالجة (chunk_size, overlap_size, do_reset)
        Router->>Mongo: جلب ملف محدد أو جميع ملفات المشروع
        opt في حال تفعيل do_reset == 1
            Router->>Mongo: حذف القطع النصية القديمة للمشروع
        end
        loop لكل ملف مستهدف
            Router->>Ctrl: قراءة محتوى الملف (TextLoader / PyMuPDFLoader)
            Ctrl->>Disk: استرجاع الملف من مجلد المشروع
            Router->>Ctrl: تقطيع النصوص مع التداخل (RecursiveCharacterTextSplitter)
            Router->>Mongo: إدخال القطع بنظام الدفعات (bulk_write) في مجموعة (chunks)
        end
        Router-->>User: نجاح المعالجة وإرجاع عدد القطع والملفات المعالجة
    end
```

<div dir="rtl">

---

### 4. شرح الطبقات البرمجية في المشروع

- **`src/routers/`**: مسؤولة عن استقبال طلبات HTTP، والتحقق من المدخلات عبر نماذج Pydantic، وإرجاع استجابات موحدة تعتمد على `ReponseSignal`.
- **`src/controllers/`**: تحتوي على منطق الأعمال الخالص مثل فحص الامتدادات والأحجام المسموحة (`DataController`)، وتجهيز مجلدات المشاريع (`ProjectController`)، وتحميل الملفات وتقطيعها (`ProceessController`).
- **`src/models/`**: تطبق نمط المستودع (**Repository Pattern**) للتعامل مع مجموعات MongoDB الثلاث (`projects`، `assets`، `chunks`) مع إنشاء الفهارس تلقائياً عند التهيئة.
- **`src/helpers/`**: إدارة الإعدادات والمتغيرات البيئية بشكل آمن ومُنمّط عبر `pydantic-settings`.
- **`src/stores/llm/`**: واجهات قياسية لبناء محركات الذكاء الاصطناعي وتبديلها بمرونة.
- **`docker/`**: بيئة النشر الإنتاجية الكاملة وتشمل `Dockerfile` متعدد المراحل، إعدادات `Nginx`، وملف `docker-compose.yml`.

---

### 5. نقاط النهاية الأساسية (API Endpoints)

1. **فحص حالة الخدمة (`GET /api/v1/`):** يعيد اسم التطبيق وإصداره للتأكد من جاهزية الخادم.
2. **رفع ملف لمشروع (`POST /api/v1/data/upload/{project_id}`):** يتحقق من نوع وحجم الملف ثم يخزنه ويسجله في قاعدة البيانات.
3. **معالجة وتقطيع الملفات (`POST /api/v1/data/process/{project_id}`):**
   - إذا كانت قيمة `file_id` فارغة (`null`)، يقوم النظام بمعالجة **جميع** ملفات المشروع تلقائياً.
   - إذا تم تمرير اسم الملف المخزن (`asset_name`) في `file_id`، يعالج النظام هذا الملف فقط.
   - عند تمرير `"do_reset": 1`، يتم مسح القطع القديمة الخاصة بالمشروع قبل إدراج القطع الجديدة.

---

### 6. دليل التشغيل السريع

#### أولاً: النشر في بيئة الإنتاج عبر Docker (موصى به للإنتاج)

1. الدخول إلى مجلد `docker` ونسخ ملف الإعدادات البيئية:
   ```bash
   cd docker
   cp .env.example .env
   ```
   *(قم بتعديل كلمة مرور قاعدة البيانات `MONGO_INITDB_ROOT_PASSWORD` في ملف `.env` قبل النشر الفعلي).*

2. بناء وتشغيل جميع الخدمات في الخلفية:
   ```bash
   docker compose up -d --build
   ```

3. الوصول إلى واجهة التوثيق التفاعلية (Swagger UI):
   - عبر البوابة العكسية Nginx: `http://localhost/docs`
   - أو مباشرة عبر منفذ التطبيق المحلي: `http://127.0.0.1:8000/docs`

#### ثانياً: التشغيل في بيئة التطوير المحلية

1. تفعيل بيئة العمل وتثبيت الحزم المثبتة الإصدار:
   ```bash
   conda activate fastapi-env
   python -m pip install -r src/requirements.txt
   ```

2. إعداد ملف `.env` داخل مجلد `src` وتشغيل الخادم:
   ```bash
   cd src
   cp .env.example .env
   python -m uvicorn main:app --reload
   ```

</div>
