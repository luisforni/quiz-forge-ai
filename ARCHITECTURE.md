# Arquitectura de Quiz Forge AI

Este documento describe el comportamiento del sistema, con foco en el flujo Empezar quiz, y detalla que hace cada archivo, cada clase y cada funcion.

## 1. Vista general

El sistema tiene cuatro bloques:

1. Frontend Next.js: interfaz para gestionar conocimiento y ejecutar quizzes.
2. Backend FastAPI: expone endpoints, orquesta agentes y persiste estado.
3. PostgreSQL + pgvector: guarda temas, sesiones y vectores de embeddings.
4. Proveedor LLM/Embeddings (Ollama u otros): genera preguntas, explicaciones y reporte.

## 2. Flujo completo al pulsar Empezar quiz

### 2.1 En frontend

Archivo frontend/src/app/quiz/page.tsx:

1. El usuario completa tema, modo y cantidad de preguntas.
2. handleStart ejecuta createSession(topic_id, num_questions, knowledge_mode, language).
3. Si createSession responde OK, guarda session_id y llama fetchNextQuestion(session_id).
4. fetchNextQuestion llama getNextQuestion(session_id) para traer o generar la siguiente pregunta.
5. Si llega pregunta:
   - actualiza estado de pantalla,
   - muestra tarjeta de pregunta.
6. Si is_finished o no hay pregunta:
   - pasa a pantalla final.

Cliente API usado: frontend/src/lib/api.ts.

### 2.2 En backend: crear sesion

Endpoint: POST /api/quiz/sessions en backend/app/api/quiz.py

1. create_session recibe SessionCreate.
2. Busca el tema para guardar topic_name amigable.
3. Crea QuizState inicial (Pydantic).
4. Crea registro QuizSession con state_json serializado.
5. Persiste en DB.
6. Devuelve session_id y num_questions.

### 2.3 En backend: pedir siguiente pregunta

Endpoint: GET /api/quiz/sessions/{session_id}/next-question en backend/app/api/quiz.py

1. next_question carga QuizSession desde DB.
2. Deserializa state_json a QuizState.
3. Si ya existe pregunta para current_question_index, la devuelve (evita regenerar).
4. Si se alcanzo num_questions, devuelve is_finished=true.
5. Si hay que generar:
   - calcula question_num,
   - llama generate_single_question(state, question_num).
6. Al volver, agrega Question al estado,
7. reserializa state_json,
8. commit DB,
9. responde payload de pregunta.

### 2.4 Generacion de pregunta (agente)

Funcion central: generate_single_question en backend/app/agents/question_agent.py

Pasos:

1. Resuelve idioma humano desde LANGUAGE_NAMES.
2. Si knowledge_mode es rag o hybrid:
   - llama _rag_context(topic_id, k=4),
   - _rag_context usa retriever híbrido y ejecuta retrieve en hilo aparte con asyncio.to_thread para no bloquear el event loop.
3. Arma prompt _PROMPT_SINGLE con contexto (si existe).
4. Hace hasta 3 intentos variando temperatura.
5. Llama al LLM via create_llm(...).ainvoke(...).
6. Normaliza response.content:
   - si viene lista de bloques, concatena texto,
   - si viene string, lo usa directo.
7. Extrae JSON con _extract_json_object.
8. Repara JSON con repair_json.
9. Valida campos text y correct_answer.
10. Devuelve objeto Question listo para persistir.

### 2.5 Resolucion de conocimiento (RAG)

- backend/app/rag/retriever.py:
  - HybridRetriever._vector_search: busca por similitud vectorial en PGVector.
  - HybridRetriever._bm25_rerank: reranking lexical BM25 sobre candidatos.
  - HybridRetriever.retrieve: combina ambos enfoques.
- backend/app/rag/indexer.py:
  - get_vector_store: crea PGVector store.
  - index_documents: inserta chunks.
  - delete_by_topic: borra embeddings de un tema.

### 2.6 Autoevaluacion y avance de pregunta

Endpoint: POST /api/quiz/sessions/{session_id}/self-evaluate en backend/app/api/quiz.py

1. self_evaluate carga sesion y pregunta actual.
2. Mapea resultado flashcard a score:
   - correct=1.0, skip=0.5, wrong=0.0.
3. Crea Evaluation y la agrega al estado.
4. Incrementa current_question_index.
5. Si state.is_finished:
   - llama reporter_agent(state) para generar reporte final.
6. Guarda state_json, score_percent y completed.
7. Devuelve is_finished, score_percent y report (si aplica).

### 2.7 Explicacion profunda por streaming

Endpoint: GET /api/quiz/sessions/{session_id}/extend en backend/app/api/quiz.py

1. Resuelve pregunta objetivo (por query param o ultima evaluada).
2. Crea token_stream como generador async.
3. Invoca LLM en modo streaming.
4. Emite eventos SSE:
   - start,
   - token,
   - done.
5. Frontend concatena tokens en pantalla.

## 3. Inventario de archivos: que hace cada fichero

## 3.1 Raiz

- docker-compose.yml: define servicios postgres, ollama, backend y frontend, puertos, volumenes y dependencias.
- .env.example: plantilla de variables de entorno.
- .gitignore: exclusiones de Git.
- README.md: guia de uso y ejecucion.
- ARCHITECTURE.md: este documento tecnico.

## 3.2 Backend raiz

- backend/Dockerfile: imagen Python, instala dependencias y levanta uvicorn.
- backend/pyproject.toml: metadatos del proyecto, dependencias, tooling (ruff, pytest).
- backend/init.sql: habilita extensiones vector y pg_trgm.
- backend/tests/__init__.py: paquete de tests (vacio).

## 3.3 Backend aplicacion

- backend/app/__init__.py: marca paquete Python.
- backend/app/main.py: crea FastAPI app, CORS, routers, healthcheck y manejador global de excepciones.

### API

- backend/app/api/__init__.py: paquete API.
- backend/app/api/knowledge.py: CRUD de temas e ingestion de conocimiento.
- backend/app/api/providers.py: lista proveedores/modelos disponibles y proveedor activo.
- backend/app/api/quiz.py: ciclo de sesion de quiz, preguntas, autoevaluacion, reporte y stream SSE.

### Core

- backend/app/core/__init__.py: paquete core.
- backend/app/core/config.py: clase Settings y singleton settings.
- backend/app/core/database.py: engine async, session factory, Base ORM, get_db e init_db.

### LLM

- backend/app/llm/__init__.py: paquete llm.
- backend/app/llm/factory.py: fabrica de chat models y embeddings segun proveedor.

### Models

- backend/app/models/__init__.py: paquete models.
- backend/app/models/topic.py: entidad SQLAlchemy Topic.
- backend/app/models/session.py: entidad SQLAlchemy QuizSession.

### Graph

- backend/app/graph/__init__.py: paquete graph.
- backend/app/graph/state.py: modelos Pydantic de estado (Question, Evaluation, QuizState, KnowledgeMode).
- backend/app/graph/quiz_graph.py: grafo LangGraph con nodos de agentes (actualmente auxiliar, flujo principal va por endpoints API).

### Agents

- backend/app/agents/__init__.py: paquete agents.
- backend/app/agents/question_agent.py: generacion de preguntas por LLM + contexto RAG opcional.
- backend/app/agents/evaluator_agent.py: evaluacion textual estricta y explicacion extendida (no es el flujo flashcard principal, pero queda disponible).
- backend/app/agents/reporter_agent.py: genera reporte final de sesion.

### RAG

- backend/app/rag/__init__.py: paquete rag.
- backend/app/rag/chunker.py: carga documentos y genera chunks.
- backend/app/rag/indexer.py: indexacion y borrado en PGVector.
- backend/app/rag/retriever.py: recuperacion hibrida vector + BM25.

## 3.4 Frontend raiz

- frontend/Dockerfile: build multi-stage de Next.js standalone.
- frontend/package.json: scripts y dependencias.
- frontend/next.config.ts: rewrites de /api al backend y proxyTimeout.
- frontend/tailwind.config.ts: configuracion de Tailwind y plugin typography.
- frontend/postcss.config.mjs: plugins postcss.
- frontend/tsconfig.json: configuracion TypeScript.
- frontend/public/.gitkeep: mantiene carpeta public en git.

## 3.5 Frontend src

### App

- frontend/src/app/globals.css: directivas base de Tailwind.
- frontend/src/app/layout.tsx: layout raiz, fuentes, LanguageProvider y NavBar.
- frontend/src/app/page.tsx: home con accesos a Knowledge y Quiz.
- frontend/src/app/knowledge/page.tsx: UI de temas y subida de documentos.
- frontend/src/app/quiz/page.tsx: UI principal del quiz (setup, flashcard, final).
- frontend/src/app/dashboard: carpeta reservada, sin archivos.

### Components

- frontend/src/components/ui/navbar.tsx: barra superior y navegacion.
- frontend/src/components/ui/language-switcher.tsx: selector de idioma con dropdown.
- frontend/src/components/knowledge: carpeta reservada, sin archivos.
- frontend/src/components/quiz: carpeta reservada, sin archivos.

### Context

- frontend/src/context/language.tsx: contexto React para idioma y traductor t(key).

### Lib

- frontend/src/lib/api.ts: cliente HTTP/SSE para todos los endpoints backend.
- frontend/src/lib/i18n.ts: catalogo de traducciones y tipos de keys/idiomas.
- frontend/src/lib/utils.ts: helper cn para merge de clases CSS.

### Types

- frontend/src/types: carpeta reservada, sin archivos.

## 4. Clases y funciones: detalle por archivo

## 4.1 backend/app/main.py

### Funciones

- lifespan(app): ejecuta init_db al arranque.
- global_exception_handler(request, exc): captura excepcion no controlada y devuelve 500 JSON.
- health(): endpoint de verificacion.

### Objetos

- app: instancia FastAPI principal.

## 4.2 backend/app/core/config.py

### Clases

- Settings(BaseSettings): contiene toda configuracion de app, DB, LLM, embeddings, RAG y CORS.

### Objetos

- settings: singleton de configuracion cargado desde entorno.

## 4.3 backend/app/core/database.py

### Clases

- Base(DeclarativeBase): base declarativa SQLAlchemy para modelos ORM.

### Funciones

- get_db(): dependency FastAPI que entrega AsyncSession.
- init_db(): crea tablas registradas en metadata.

### Objetos

- engine: motor async SQLAlchemy.
- AsyncSessionLocal: factory de sesiones.

## 4.4 backend/app/llm/factory.py

### Clases

- LLMProvider(StrEnum): enum de proveedores soportados.

### Funciones

- create_llm(provider, model, temperature, streaming, **kwargs): crea instancia de chat model segun proveedor.
- create_embeddings(provider, model): crea embeddings segun proveedor.
- get_embeddings(): cachea embeddings con lru_cache.

## 4.5 backend/app/models/topic.py

### Clases

- Topic(Base): tabla topics con id, name, description, created_at, updated_at.

## 4.6 backend/app/models/session.py

### Clases

- QuizSession(Base): tabla quiz_sessions con estado serializado y metrica de sesion.

## 4.7 backend/app/graph/state.py

### Tipos y clases

- KnowledgeMode: literal rag/direct/hybrid.
- Question(BaseModel): estructura de pregunta generada.
- Evaluation(BaseModel): estructura de evaluacion.
- QuizState(BaseModel): estado total de sesion.

### Propiedades de QuizState

- current_question: retorna la pregunta actual o None.
- is_finished: indica fin de sesion.
- score_percent: calcula porcentaje acumulado.

## 4.8 backend/app/graph/quiz_graph.py

### Funciones

- _route_after_evaluation(state): ruta condicional post evaluacion.
- _route_after_questions(state): ruta condicional post preguntas.
- build_quiz_graph(): arma y compila StateGraph.

### Objetos

- quiz_graph: grafo compilado.

## 4.9 backend/app/api/knowledge.py

### Clases

- TopicCreate(BaseModel): payload para crear tema.
- TopicResponse(BaseModel): respuesta de tema.
- TextIngest(BaseModel): payload de ingestion manual.

### Funciones endpoint

- list_topics(db): lista temas.
- create_topic(body, db): crea tema.
- delete_topic(topic_id, db): elimina tema y vectores asociados.
- upload_document(topic_id, file, db): sube documento y lo indexa.
- ingest_text(topic_id, body, db): indexa texto libre.

### Constantes

- ALLOWED_EXTENSIONS: extensiones permitidas para upload.

## 4.10 backend/app/api/providers.py

### Clases

- ProviderInfo(BaseModel): estructura de proveedor para UI.

### Funciones endpoint

- list_providers(): lista proveedores y marca activo.
- current_provider(): devuelve configuracion actual de provider/model.

### Constantes

- PROVIDER_MODELS: mapa de modelos por proveedor.

## 4.11 backend/app/api/quiz.py

### Clases

- SessionCreate(BaseModel): payload para iniciar sesion.
- SelfEvaluationSubmit(BaseModel): payload flashcard de evaluacion.

### Funciones auxiliares

- _sse(event, data): serializa evento SSE.

### Funciones endpoint

- create_session(body, db): crea sesion y estado inicial.
- next_question(session_id, db): devuelve pregunta existente o genera nueva.
- get_session(session_id, db): devuelve estado resumido de sesion.
- self_evaluate(session_id, body, db): guarda resultado flashcard y cierra sesion si corresponde.
- extend_explanation(session_id, question_id, db): stream SSE de explicacion profunda.
- get_report(session_id, db): devuelve reporte final y score.

### Funcion interna en endpoint

- token_stream(): generador async de eventos SSE para extend_explanation.

## 4.12 backend/app/agents/question_agent.py

### Constantes y objetos

- _PROMPT_SINGLE: prompt de generacion de una pregunta.
- LANGUAGE_NAMES: codigo idioma -> nombre en ingles.

### Funciones

- _extract_json_object(raw): extrae primer objeto JSON util.
- _rag_context(topic_id, k): recupera chunks de contexto via retriever hibrido.
- generate_single_question(state, question_num): genera y valida una pregunta.
- question_agent(state): genera lote completo de preguntas (camino legacy).

## 4.13 backend/app/agents/evaluator_agent.py

### Constantes

- _EVAL_PROMPT: prompt de evaluacion estricta.
- _EXTEND_PROMPT: prompt de explicacion extendida.

### Funciones

- evaluator_agent(state): evalua respuesta textual vs correcta usando LLM.
- extend_explanation_agent(state): amplia explicacion de la ultima evaluacion.

## 4.14 backend/app/agents/reporter_agent.py

### Constantes

- _PROMPT: prompt de reporte final.

### Funciones

- reporter_agent(state): genera reporte en markdown de la sesion.

## 4.15 backend/app/rag/chunker.py

### Funciones

- _load_raw(file_path): carga documentos segun extension.
- chunk_file(file_path, topic_id): divide documento en chunks y agrega metadata.
- chunk_text(text, topic_id, source): divide texto libre en chunks.

## 4.16 backend/app/rag/indexer.py

### Funciones

- get_vector_store(collection_name): inicializa PGVector.
- index_documents(documents, collection_name): inserta documentos en store vectorial.
- delete_by_topic(topic_id, collection_name): elimina vectores por topic_id.

### Constantes

- _PG_CONNECTION: conversion de URL asyncpg a psycopg para PGVector.

## 4.17 backend/app/rag/retriever.py

### Clases

- HybridRetriever: retriever hibrido para combinar similitud vectorial + BM25.

### Metodos de HybridRetriever

- __init__(topic_id, collection_name): prepara store y filtros.
- _vector_search(query, k): recupera candidatos vectoriales.
- _bm25_rerank(query, docs, k): rerank lexical por BM25.
- retrieve(query, k): pipeline final de recuperacion.

### Funciones

- get_retriever(topic_id): factory de HybridRetriever.

## 4.18 frontend/src/lib/api.ts

### Interfaces

- Topic
- Question
- SessionCreated
- NextQuestionResult
- SelfEvalResult

### Funciones

- getTopics()
- createTopic(name, description)
- deleteTopic(id)
- uploadDocument(topicId, file)
- ingestText(topicId, text, source)
- createSession(topic_id, num_questions, knowledge_mode, language)
- getNextQuestion(sessionId)
- selfEvaluate(sessionId, result)
- extendExplanation(sessionId, questionId)

## 4.19 frontend/src/context/language.tsx

### Tipos e interfaces

- LanguageContextValue: contrato del contexto de idioma.

### Funciones

- LanguageProvider({ children }): proveedor de idioma para toda la app.
- setLang(l): guarda idioma en estado y localStorage.
- t(key): traduce key con fallback.
- useLanguage(): hook para consumir el contexto.

### Objetos

- LanguageContext: contexto React con valores por defecto.

## 4.20 frontend/src/lib/i18n.ts

### Tipos y objetos

- Language: union de idiomas soportados.
- LANGUAGES: metadata de idioma (nombre y bandera).
- translations: diccionario completo de textos UI por idioma.
- TranslationKey: union tipada de keys de traduccion.

## 4.21 frontend/src/app/layout.tsx

### Objetos

- metadata: metadata SEO basica.

### Funciones

- RootLayout({ children }): layout raiz que envuelve toda la app.

## 4.22 frontend/src/app/page.tsx

### Funciones

- Home(): landing con accesos a secciones principales.

## 4.23 frontend/src/app/knowledge/page.tsx

### Funciones

- KnowledgePage(): pagina de gestion de temas/documentos.
- handleCreate(e): crea tema.
- handleDelete(id): elimina tema.
- handleUpload(topicId, file): sube e indexa documento.

## 4.24 frontend/src/app/quiz/page.tsx

### Tipos e interfaces

- Phase
- CardPhase
- SelfResult
- KnowledgeMode
- Mode

### Funciones

- getModes(t): construye opciones de modo para UI.
- QuizPage(): componente principal del flujo de quiz.
- fetchNextQuestion(sid): obtiene siguiente pregunta del backend.
- handleStart(e): crea sesion y dispara primera carga.
- revealAnswer(): da vuelta tarjeta pregunta/respuesta.
- closeEventSource(): cierra stream SSE activo.
- handleDeepen(): inicia explicacion profunda SSE.
- handleMark(result): registra autoevaluacion y avanza.
- handleRestart(): reinicia estado de UI.
- DifficultyBadge({ difficulty }): badge visual por dificultad.

## 4.25 frontend/src/components/ui/navbar.tsx

### Funciones

- NavBar(): barra superior y enlaces principales.

## 4.26 frontend/src/components/ui/language-switcher.tsx

### Funciones

- LanguageSwitcher(): dropdown para cambiar idioma.
- onClickOutside(e): cierra dropdown al click externo.
- onEscape(e): cierra dropdown al presionar Escape.

## 4.27 frontend/src/lib/utils.ts

### Funciones

- cn(...inputs): combina y normaliza clases CSS con clsx + tailwind-merge.

## 4.28 Archivos de configuracion frontend

- frontend/next.config.ts:
  - nextConfig: activa standalone, proxyTimeout y rewrites /api.
- frontend/tailwind.config.ts:
  - config: contenido, tema y plugin typography.
- frontend/postcss.config.mjs:
  - config: plugins tailwindcss/autoprefixer.
- frontend/tsconfig.json: opciones TypeScript.

## 5. Notas de diseño y comportamiento

1. Persistencia del estado de quiz:
   - Se guarda serializado en state_json para simplificar reanudacion de sesiones.

2. Generacion on-demand:
   - next_question genera una sola pregunta por vez, reduciendo costo inicial.

3. Autoevaluacion actual:
   - En flujo principal, la evaluacion es por opcion elegida por el usuario.
   - evaluator_agent queda disponible para un flujo de correccion textual mas estricto.

4. RAG hibrido:
   - Recupera por vector y reranquea por BM25 para mejorar relevancia.

5. Robustez ante respuestas LLM:
   - Se repara JSON con json-repair.
   - Se normaliza contenido cuando el proveedor devuelve lista de bloques.

6. Streaming de explicacion:
   - SSE simplifica mostrar texto incremental sin polling.

## 6. Secuencia simplificada Empezar quiz

1. Frontend handleStart -> createSession.
2. Backend create_session -> guarda QuizState inicial.
3. Frontend fetchNextQuestion -> getNextQuestion.
4. Backend next_question -> generate_single_question.
5. question_agent:
   - opcional _rag_context,
   - llamada LLM,
   - parse/repair JSON,
   - devuelve Question.
6. Backend guarda Question en state_json.
7. Frontend muestra tarjeta.
8. Usuario marca resultado -> selfEvaluate.
9. Backend actualiza Evaluation y avanza indice.
10. Si no termina -> volver a paso 3.
11. Si termina -> reporter_agent genera reporte final.
12. Frontend muestra resumen y reporte.
