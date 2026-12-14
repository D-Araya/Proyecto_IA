# Decisión de Estrategia de Personalización — Cotizador_Admin

## 1. De qué trata el proyecto
**Cotizador_Admin** es una aplicación web de gestión comercial y cotización técnica para **M&L Ingeniería Naval SpA** (servicios marítimos e ingeniería naval en Chile).

El asistente de IA tiene como objetivo responder dudas del equipo comercial y administrativo sobre procedimientos internos y reglas del negocio, apoyándose en la documentación vigente y en el estado actual de las cotizaciones.

---

## 2. Estrategia elegida: **RAG** (descartando PEFT y Fine-Tuning completo)

Para este proyecto se elige **RAG (Retrieval-Augmented Generation)** apoyado en un buen *system prompt* y consultas a la API del sistema, por las siguientes razones:

1. **Control de permisos por rol:**
   Hay documentación visible para asesores y otra reservada solo para administración (como autorizaciones especiales de margen). Con **RAG**, el sistema filtra los documentos según el usuario *antes* de enviarlos al modelo. Con **PEFT** o **Fine-Tuning**, todo queda mezclado en el entrenamiento y no se puede controlar con certeza qué muestra.

2. **Reglas que cambian y datos en tiempo real:**
   Las políticas internas se actualizan por versión y los estados o montos de una cotización cambian todo el tiempo. **RAG** permite actualizar la información en segundos solo reindexando los documentos, sin tener que reentrenar el modelo cada vez.

3. **Trazabilidad, citas y menos alucinaciones:**
   El asistente debe citar el documento de origen y responder explícitamente cuando no tiene información suficiente, en lugar de inventar reglas. **RAG** nos permite saber exactamente qué fragmentos leyó el modelo antes de responder.

4. **Costo y simplicidad:**
   El proyecto ya funciona consumiendo Gemini por API (`gemini-2.5-flash`), sin GPUs ni infraestructura de entrenamiento. **Fine-Tuning completo** sería muy caro y riesgoso para este caso, y **PEFT** solo tendría sentido si el problema fuera moldear un estilo o formato muy rígido, pero aquí el desafío es consultar **conocimiento cambiante y con permisos**.

---

## 3. Conclusión
**RAG** cubre todas las necesidades actuales del proyecto con menor costo, mayor seguridad y mantenimiento simple. Solo se evaluaría sumar **PEFT** en el futuro si se necesitara estandarizar un formato o tono técnico complejo que no pueda resolverse con instrucciones en el prompt.