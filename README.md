# Quiz Forge AI

Sistema de quizzes técnicos con IA multiagente y soporte de base documental (RAG).

## Que hace el proyecto

- Permite crear temas de estudio.
- Permite subir documentos por tema (PDF, DOCX, TXT, MD, RST).
- Indexa contenido en PostgreSQL + pgvector.
- Genera preguntas con LLM por cada sesion.
- Permite autoevaluacion tipo flashcard (Lo se, Repasar, No se).
- Genera reporte final de la sesion.
- Soporta explicaciones profundas por streaming (SSE).
- Soporta interfaz multilenguaje.

## Arquitectura de alto nivel

- Frontend: Next.js 15 + React 19 + Tailwind.
- Backend: FastAPI + SQLAlchemy Async + LangChain/LangGraph.
- Base de datos: PostgreSQL con extension pgvector.
- LLM/Embeddings: Ollama u otros proveedores compatibles.

## Requisitos

- Docker y Docker Compose.
- Opcional para desarrollo local sin Docker:
  - Python 3.11+
  - Node.js 22+
  - npm

## Variables de entorno

Crear archivo .env en la raiz usando .env.example como base.

Variables principales:

- POSTGRES_USER
- POSTGRES_PASSWORD
- POSTGRES_DB
- LLM_PROVIDER
- LLM_MODEL
- EMBEDDING_PROVIDER
- EMBEDDING_MODEL
- OLLAMA_BASE_URL
- OPENAI_API_KEY / ANTHROPIC_API_KEY / GROQ_API_KEY (segun proveedor)

Nota para Docker: en docker-compose.yml el backend usa OLLAMA_BASE_URL=http://host.docker.internal:11434, por lo que Ollama debe estar accesible desde el host.

## Ejecucion recomendada (Docker)

1. Construir imagenes:

```bash
docker compose build
```

2. Levantar servicios:

```bash
docker compose up
```

3. Accesos:

- Frontend: http://localhost:3001
- Backend: http://localhost:8000
- Health backend: http://localhost:8000/health
- Postgres: localhost:5432

4. Detener:

```bash
docker compose down
```

5. Detener y borrar volumenes:

```bash
docker compose down -v
```

## Ejecucion local (sin Docker)

### Backend

1. Entrar en carpeta backend.
2. Instalar dependencias:

```bash
pip install -e .
```

3. Ejecutar API:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

1. Entrar en carpeta frontend.
2. Instalar dependencias:

```bash
npm install
```

3. Ejecutar en desarrollo:

```bash
npm run dev
```

4. Abrir http://localhost:3000 (o el puerto que muestre Next).

## Flujo funcional rapido

1. Ir a Knowledge Base.
2. Crear un tema.
3. Subir documentos al tema (opcional pero recomendado para modo rag/hybrid).
4. Ir a Hacer quiz.
5. Elegir tema, modo de conocimiento y numero de preguntas.
6. Pulsar Empezar quiz.
7. Marcar cada respuesta como Lo se / Repasar / No se.
8. Revisar reporte final.

## Endpoints principales

### Knowledge

- GET /api/knowledge/topics
- POST /api/knowledge/topics
- DELETE /api/knowledge/topics/{topic_id}
- POST /api/knowledge/topics/{topic_id}/upload
- POST /api/knowledge/topics/{topic_id}/ingest-text

### Quiz

- POST /api/quiz/sessions
- GET /api/quiz/sessions/{session_id}/next-question
- POST /api/quiz/sessions/{session_id}/self-evaluate
- GET /api/quiz/sessions/{session_id}/extend
- GET /api/quiz/sessions/{session_id}/report
- GET /api/quiz/sessions/{session_id}

### Providers

- GET /api/providers
- GET /api/providers/current

## Solucion de problemas frecuentes

### Error de build Docker tipo parent snapshot does not exist

Limpiar cache de build:

```bash
docker builder prune -f
docker compose build --no-cache frontend
```

### Error Question generation failed: 'list' object has no attribute 'strip'

Ya se encuentra corregido en agentes del backend para normalizar response.content cuando el proveedor devuelve content blocks en lista.

### Error de timeout/proxy en frontend al generar pregunta

Se usa proxyTimeout ampliado en Next para reducir cortes por latencia de modelo.

## Notas de desarrollo

- El backend guarda estado de sesion serializado en state_json.
- El quiz usa generacion por demanda de cada pregunta (no pre-genera todo al inicio).
- El modo de evaluacion actual es autoevaluacion del usuario (flashcard), no correccion estricta por texto libre en el endpoint principal.

## Documentacion tecnica detallada

Ver ARCHITECTURE.md para:

- flujo completo al pulsar Empezar quiz,
- funcion de cada archivo,
- descripcion de cada clase y funcion del proyecto.
