# Database Design — J.A.R.V.I.S. 2.0

**Engine:** SQLite (`jarvis_memory.db` in `JARVIS_DATA_DIR`) + ChromaDB (for embeddings).

## 1. Core SQLite Tables
1. **`devices`**: `id (PK)`, `name`, `platform (pc/web/android)`, `token_hash`, `role`, `paired_at`, `revoked`
2. **`sessions`**: `id (PK)`, `device_id (FK)`, `title`, `created_at`, `updated_at`
3. **`messages`**: `id (PK)`, `session_id (FK)`, `role (user/assistant/system)`, `content`, `lang`, `ts`
4. **`notes`**: `id (PK)`, `content`, `tags`, `ts`
5. **`tasks`**: `id (PK)`, `title`, `status (pending/done)`, `due_at`, `ts`
6. **`audit_logs`**: `id (PK)`, `device_id`, `tool_name`, `risk_tier`, `args_json`, `approved`, `status`, `ts`

## 2. Vector Store (ChromaDB)
- **Collection `knowledge_docs`:** Chunked local docs with metadata (`source_path`, `chunk_index`, `updated_at`).
- **Collection `episodic_memory`:** Summarized past conversations and user preferences for semantic recall.
