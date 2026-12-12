# NutriCare AI — System Architecture

**Project Name:** NutriCare AI  

**Document Type:** System Architecture  

**Version:** 0.1  

**Status:** Draft  

**Architecture Style:** Modular Monolith  

**Last Updated:** December 2026

---

# 1. Introduction

## 1.1 Purpose

This document describes the technical architecture of NutriCare AI, including its main components, interactions, data flows, integrations, and infrastructure.

The architecture defines how the frontend, backend, AI services, Nutrition Engine, databases, and supporting infrastructure work together to provide personalized nutrition monitoring.

## 1.2 Architecture Overview

NutriCare AI adopts a Modular Monolith architecture for its initial development.

The application is divided into independently organized modules within a single backend application.

The architecture combines:

- Frontend Application

- Backend API

- Multimodal Vision AI

- Nutrition Engine

- AI Nutrition Agent

- Relational Database

- Data Workflow Orchestration

- Application Observability

- Containerized Infrastructure

This architecture aims to maintain development simplicity while allowing individual components to evolve independently.

## 1.3 Architectural Principles

The system follows these principles:

**Modularity:** Each component has a clearly defined responsibility.

**Separation of Concerns:** Business logic, data processing, AI integrations, and user interfaces are separated.

**Data Consistency:** Nutritional calculations use structured reference data.

**Provider Independence:** AI providers can be changed without rewriting the entire application.

**Scalability:** The architecture allows future improvements without requiring an immediate transition to microservices.

**Privacy and Security:** User information and application credentials must be handled securely.

---

# 2. High-Level System Architecture

The system is divided into six primary layers.

| Layer | Main Components | Responsibility |
|---|---|---|
| Presentation Layer | Streamlit | User interaction and visualization |
| Application Layer | FastAPI | API management and request handling |
| AI Layer | Vision-capable AI service and language model service | Food identification and AI consultation |
| Business Logic Layer | Nutrition Engine, Food Recognition, Portion Estimation | Core application processing |
| Data Layer | PostgreSQL, Food Nutrition Database | Data storage and retrieval |
| Infrastructure Layer | Docker, Airflow, Elasticsearch, Kibana | Deployment, workflow orchestration, and observability |

## 2.1 High-Level Architecture Diagram

```mermaid

flowchart TB

    USER[User]

    subgraph PRESENTATION["Presentation Layer"]

        FRONTEND[Streamlit Frontend]

    end

    subgraph APPLICATION["Application Layer"]

        API[FastAPI Backend]

        AUTH[User Profile and Access Management]

        ENDPOINTS[API Endpoints]

    end

    subgraph BUSINESS["Business Logic Layer"]

        FOOD[Food Recognition]

        PORTION[Portion Estimation]

        ENGINE[Nutrition Engine]

        TRACKER[Daily Nutrition Tracking]

        AGENT[AI Nutrition Agent]

    end

    subgraph AI["AI Integration Layer"]

        VISION[Vision AI Provider]

        LLM[LLM Provider]

    end

    subgraph DATA["Data Layer"]

        DB[(PostgreSQL)]

        FOODDB[(Food Nutrition Database)]

        STORAGE[Image Storage]

    end

    subgraph INFRA["Infrastructure Layer"]

        AIRFLOW[Apache Airflow]

        ES[(Elasticsearch)]

        KIBANA[Kibana]

    end

    USER --> FRONTEND

    FRONTEND --> API

    API --> AUTH

    API --> ENDPOINTS

    ENDPOINTS --> FOOD

    ENDPOINTS --> PORTION

    ENDPOINTS --> ENGINE

    ENDPOINTS --> TRACKER

    ENDPOINTS --> AGENT

    FOOD --> VISION

    AGENT --> LLM

    FOOD --> STORAGE

    FOOD --> DB

    PORTION --> DB

    ENGINE --> FOODDB

    ENGINE --> DB

    TRACKER --> DB

    AGENT --> DB

    AIRFLOW --> FOODDB

    AIRFLOW --> DB

    API -. Logs .-> ES

    AIRFLOW -. Logs .-> ES

    ES --> KIBANA

```

The diagram represents logical interactions. Actual implementation details and deployment connections may be refined during development.

---

# 3. System Components

## 3.1 Frontend Application

**Technology:** Streamlit

**Directory:** `frontend/`

The frontend provides the user interface for interacting with NutriCare AI.

Main responsibilities:

- User profile management.

- Food image uploads.

- Food identification confirmation.

- Manual food input.

- Portion adjustment.

- Daily nutrition tracking.

- Nutrition dashboard.

- AI nutrition consultation.

### Frontend Modules

| Module | File | Responsibility |
|---|---|---|
| Main Application | app.py | Application entry point |
| Dashboard | dashboard.py | Nutritional overview |
| User Profile | user_profile.py | Personal information |
| Food Recognition | food_recognition.py | Image upload and recognition |
| Nutrition Tracking | nutrition_tracking.py | Daily intake records |
| Nutrition Consultation | nutrition_consultation.py | AI conversation interface |

The frontend communicates with the backend through HTTP API requests.

Business calculations should remain in the backend rather than being implemented independently in the frontend.

## 3.2 Backend Application

**Technology:** Python + FastAPI

**Directory:** `backend/app/`

The backend is responsible for managing application logic and communication between system components.

Main responsibilities:

- Handling API requests.

- Validating user input.

- Managing user profiles.

- Managing nutritional targets.

- Coordinating AI integrations.

- Executing nutritional calculations.

- Storing and retrieving application data.

- Managing AI consultation context.

### Backend Modules

| Module | Responsibility |
|---|---|
| API Endpoints | Receive and process application requests |
| Core | Configuration and logging |
| Schemas | Request and response validation |
| Models | Database entities |
| Services | Core business logic |
| Integrations | External AI provider connections |
| Database | Database connection and repositories |

The backend acts as the central application controller.

## 3.3 Food Recognition Service

**Technology:** Vision-capable AI service (provider and model to be determined)

**Directory:** `backend/app/services/food_recognition/`

The Food Recognition Service identifies food items from uploaded images.

Primary responsibilities:

1. Receive food images.

2. Send image inputs to the selected Vision AI provider.

3. Receive structured food identification results.

4. Validate the returned information.

5. Present predicted food items to the user.

6. Store confirmed recognition results.

### Provider Selection Considerations

The specific Vision AI provider and model have not been selected yet. The selection will be made after technical evaluation using criteria such as:

- Food recognition quality, especially for Indonesian and mixed dishes.

- Ability to process food images and return structured outputs.

- Reliability and consistency of identification results.

- Latency, rate limits, and service availability.

- Usage cost and suitability for the project budget.

- Privacy, data retention, and applicable service terms.

The integration must use a provider-independent interface so the selected service can be changed without rewriting the food recognition business logic.

### Example Recognition Output

```json

{

  "recognition_id": "REC001",

  "foods": [

    {

      "food_name": "nasi putih",

      "confidence": 0.95

    },

    {

      "food_name": "ayam goreng",

      "confidence": 0.92

    }

  ],

  "status": "pending_confirmation"

}

```

The confidence values above are illustrative. Provider-specific confidence information must be validated before being used as a calibrated probability.

Food identification results are predictions, not confirmed consumption records.

Users must review and confirm the identified foods before proceeding.

## 3.4 Portion Estimation Service

**Technology:** Python + Computer Vision + User Input

**Directory:** `backend/app/services/portion_estimation/`

This service estimates the quantity of identified food items.

Potential approaches:

- Image-based portion estimation.

- Standard serving-size references.

- Manual weight input.

- User-adjusted food quantities.

The initial implementation should prioritize user confirmation and manual portion correction.

A photograph alone cannot reliably determine the exact weight of food in every situation.

### Example Input

```json

{

  "food_name": "nasi putih",

  "estimated_weight_g": 150,

  "confirmed_weight_g": 150,

  "portion_method": "user_confirmed"

}

```

The confirmed weight is used by the Nutrition Engine when calculating nutritional intake.

## 3.5 Nutrition Engine

**Technology:** Python + Pandas + NumPy

**Directory:** `backend/app/services/nutrition_engine/`

The Nutrition Engine is responsible for all nutritional calculations.

It converts confirmed food consumption records into structured nutritional information.

### Main Modules

| Module | Responsibility |
|---|---|
| calculator.py | Calculate nutritional values |
| requirements.py | Manage nutritional targets |
| intake_tracker.py | Aggregate daily nutrition intake |
| comparison.py | Compare actual intake with targets |

### Nutritional Parameters

The initial system focuses on:

- Calories (kcal)

- Carbohydrates (g)

- Fiber (g)

- Fat (g)

### Nutritional Calculation

For each nutritional parameter:

\[

Nutrient\ Intake =

\frac{Food\ Weight\ (g)}{100}

\times Nutrient\ Value\ per\ 100g

\]

### Target Comparison

\[

Achievement(\%) =

\frac{Actual\ Intake}{Daily\ Target}

\times 100

\]

\[

Remaining = Daily\ Target - Actual\ Intake

\]

All calculations must use structured nutritional reference data.

The LLM must not independently determine or invent nutritional values.

## 3.6 AI Nutrition Agent

**Technology:** Language model service (provider and model to be determined)

**Directory:** `backend/app/services/nutrition_agent/`

The AI Nutrition Agent provides conversational explanations and nutritional insights.

It receives structured information from the backend, including:

- User profile.

- Applicable nutritional targets.

- Daily nutritional consumption.

- Historical consumption records when relevant.

- Nutritional analysis results.

### Main Responsibilities

- Explain daily nutritional summaries.

- Identify differences between actual intake and targets.

- Explain nutritional information.

- Provide general dietary suggestions.

- Answer user questions about nutrition.

- Help users understand their consumption patterns.

### Model and Provider Selection

The language model and its deployment approach have not been selected yet. The final decision will be made after comparative evaluation.

Evaluation criteria may include:

- Quality and consistency of nutrition-related explanations.

- Ability to follow instructions and use structured context.

- Support for tool or function calling when required.

- Response latency and service availability.

- Usage cost and expected operating volume.

- Privacy, data retention, and deployment requirements.

The AI Agent should work with information retrieved from the database and calculated by the Nutrition Engine.

It should not independently change nutritional targets or provide medical diagnoses.

---

# 4. Data Architecture

## 4.1 Main Data Sources

NutriCare AI uses several data sources.

| Data Source | Information |
|---|---|
| User Input | Personal profiles, targets, and food records |
| Food Images | Images submitted for food identification |
| Vision AI | Food recognition results |
| Food Nutrition Database | Nutritional composition of foods |
| Nutrition Engine | Calculated intake and comparisons |
| AI Agent | Generated nutritional explanations |

## 4.2 Database Architecture

**Technology:** PostgreSQL

PostgreSQL serves as the primary relational database for application data.

Main logical entities include:

- User

- User Profile

- Nutrition Target

- Food Item

- Food Recognition

- Food Consumption

- Food Portion

- Nutrition Intake

- Nutrition Consultation

- Daily Nutrition Summary

The database should maintain relationships between user profiles, targets, food consumption records, and nutritional calculations.

## 4.3 Image Storage

Food images should be handled separately from the main relational database.

Possible storage approaches:

- Local filesystem during development.

- Object storage for deployment.

The database stores image references and metadata rather than storing large image files directly.

Image access must be restricted to authorized users.

## 4.4 Data Processing Flow

```text

USER INPUT

    |

    v

BACKEND VALIDATION

    |

    v

FOOD RECOGNITION

    |

    v

USER CONFIRMATION

    |

    v

PORTION ESTIMATION

    |

    v

FOOD DATABASE LOOKUP

    |

    v

NUTRITION CALCULATION

    |

    v

NUTRITION INTAKE RECORD

    |

    v

DAILY AGGREGATION

    |

    v

TARGET COMPARISON

    |

    v

NUTRITION ANALYSIS

```

---

# 5. AI Integration Architecture

NutriCare AI is designed to integrate with AI services that may be externally hosted or locally deployed. The specific provider, model, and deployment approach have not been selected yet.

The integration layer separates application logic from provider-specific implementations and keeps the architecture independent of any single vendor.

### Provider Abstraction

```text

                 BACKEND
                    |
           AI INTEGRATION LAYER
                    |
          +---------+---------+
          |                   |
          v                   v
     VISION ADAPTER     LANGUAGE MODEL ADAPTER
          |                   |
          v                   v
   SELECTED VISION       SELECTED LANGUAGE
     AI SERVICE           MODEL SERVICE

```

### Integration Principles

1. API credentials are stored in environment variables.

2. AI provider requests are handled through backend integrations.

3. Provider-specific responses are converted into internal structured schemas.

4. Timeouts and API failures must be handled.

5. Alternative providers may be configured when necessary.

6. AI outputs must be validated before being used by the application.

The application must not expose API credentials directly to the frontend.

---

# 6. Data Engineering Architecture

**Technology:** Apache Airflow

**Directory:** `infra/airflow/`

Apache Airflow manages scheduled and batch-oriented workflows.

It is not responsible for processing every real-time food image upload.

### 6.1 Main Airflow Use Cases

| Workflow | Responsibility |
|---|---|
| Food Database Update | Import and update food nutrition references |
| Nutrition Data Validation | Validate nutritional data quality |
| Daily Nutrition Analytics | Aggregate and analyze historical consumption |
| Scheduled Data Reporting | Generate periodic data reports |

### 6.2 Example Airflow Workflow

```text

       DATA SOURCE

            |

            v

        EXTRACT

            |

            v

        VALIDATE

            |

            v

        TRANSFORM

            |

            v

          LOAD

            |

            v

      POSTGRESQL

            |

            v

       DATA REPORT

```

### 6.3 Airflow Architecture

Airflow consists of multiple components, including:

- API Server

- Scheduler

- DAG Processor

- Executor

- Triggerer

- Metadata Database

The deployment will follow the official Apache Airflow Docker guidance.

The metadata database for Airflow should be logically separated from NutriCare AI application data.

---

# 7. Observability Architecture

**Technology:** Elasticsearch + Kibana

**Directory:** `infra/observability/`

The observability layer monitors application activity and system operations.

### 7.1 Main Components

| Component | Responsibility |
|---|---|
| Elasticsearch | Store and index logs |
| Kibana | Visualize logs and operational information |
| Logstash | Collect and process logs |
| Application Logger | Generate structured application logs |

### 7.2 Monitoring Areas

The system may monitor:

- API request activity.

- API response times.

- Application errors.

- External AI API failures.

- AI API usage and estimated costs.

- Airflow task execution.

- Database connection errors.

### 7.3 Observability Flow

```text

FRONTEND / BACKEND / AIRFLOW

             |

             v

       APPLICATION LOGS

             |

             v

          LOGSTASH

             |

             v

        ELASTICSEARCH

             |

             v

           KIBANA

             |

             v

       MONITORING DASHBOARD

```

Logs must not contain passwords, API keys, uploaded medical documents, or unnecessary personal and health information.

---

# 8. Deployment Architecture

**Technology:** Docker + Docker Compose

Docker provides isolated environments for application services.

Docker Compose manages service configuration, networking, volumes, and dependencies.

## 8.1 Proposed Docker Services

| Service | Technology | Responsibility |
|---|---|---|
| frontend | Streamlit | User interface |
| backend | FastAPI | Application API |
| postgres | PostgreSQL | Application database |
| airflow-api-server | Apache Airflow | Workflow interface and API |
| airflow-scheduler | Apache Airflow | Workflow scheduling |
| airflow-dag-processor | Apache Airflow | DAG processing |
| airflow-triggerer | Apache Airflow | Triggered workflow support |
| airflow-worker | Apache Airflow | Task execution when using CeleryExecutor |
| airflow-db | PostgreSQL | Airflow metadata storage |
| elasticsearch | Elasticsearch | Log storage and indexing |
| kibana | Kibana | Log visualization |
| logstash | Logstash | Log processing |

The final Airflow service configuration will depend on the selected executor and official deployment requirements.

Some services are optional and should not necessarily run during early application development.

## 8.2 Docker Compose Profiles

Docker Compose profiles will separate the core application from optional infrastructure.

Proposed profiles:

| Profile | Services |
|---|---|
| Default | Frontend, Backend, PostgreSQL |
| airflow | Airflow services and metadata database |
| observability | Elasticsearch, Kibana, Logstash |

This approach avoids running unnecessary infrastructure during basic application development.

## 8.3 Deployment Diagram

```text

                 DOCKER ENGINE

                       |

                 DOCKER COMPOSE

                       |

       +---------------+----------------+

       |               |                |

       v               v                v

  APPLICATION       AIRFLOW         OBSERVABILITY

       |               |                |

   +---+---+       +---+---+        +---+-------+

   |       |       |       |        |     |     |

   v       v       v       v        v     v     v

Streamlit FastAPI Scheduler Worker  ES  Kibana Logstash

            |

            v

        PostgreSQL

```

External AI services are accessed through the backend network connection. A locally deployed model, if selected later, may require its own runtime service. The model deployment approach remains undecided.

---

# 9. Security Architecture

Security is an important part of NutriCare AI because the application processes personal information and potentially sensitive health-related information.

## 9.1 Authentication and Authorization

- Users must authenticate before accessing personal information.

- Users must only access their own records.

- Backend endpoints must validate authorization.

- Passwords must be stored using secure password hashing.

## 9.2 API Credential Management

- Store API keys in `.env`.

- Do not commit `.env` files.

- Use `.env.example` for variable documentation.

- Restrict access to provider credentials.

- Avoid exposing secrets in application logs.

## 9.3 Data Protection

- Limit collection of personal information.

- Restrict image and food record access.

- Apply appropriate retention and deletion policies.

- Protect database credentials.

- Use secure network connections in production.

- Avoid sending unnecessary personal information to external AI providers.

## 9.4 AI Output Validation

- Validate structured model responses.

- Require food confirmation.

- Allow portion corrections.

- Use database-backed nutritional calculations.

- Present estimates with appropriate uncertainty.

- Avoid presenting AI output as medical diagnosis or prescription.

---

# 10. End-to-End System Workflow

The following workflow describes how the system processes a food image.

### Step 1: User Input

The user uploads a food image through the Streamlit interface.

### Step 2: Backend Request

The frontend sends the image to the FastAPI backend.

### Step 3: Food Recognition

The backend calls the selected Vision AI provider.

### Step 4: Identification Confirmation

The recognition results are displayed to the user for review.

### Step 5: Portion Estimation

The user confirms or adjusts the estimated food quantity.

### Step 6: Nutrition Database Lookup

The backend retrieves the nutritional composition of the confirmed food items.

### Step 7: Nutrition Calculation

The Nutrition Engine calculates the nutritional values based on the confirmed food quantities.

### Step 8: Intake Recording

The backend stores the consumption and calculated nutritional values.

### Step 9: Daily Tracking

The system aggregates nutritional intake and compares it with the applicable daily targets.

### Step 10: AI Consultation

The AI Nutrition Agent receives structured nutrition information and provides contextual explanations.

### Step 11: Dashboard Visualization

The frontend displays the updated nutritional summary.

---

# 11. Error Handling and Reliability

The architecture must account for failures in individual components.

| Component | Potential Failure | Handling Strategy |
|---|---|---|
| Frontend | API unavailable | Display an appropriate error |
| Backend | Invalid request | Return validation error |
| Vision AI | Provider unavailable | Retry or use configured alternative |
| Vision AI | Unclear identification | Request user confirmation or manual input |
| Portion Estimation | Missing quantity | Request manual quantity |
| Nutrition Database | Food not found | Allow manual selection or data review |
| Nutrition Engine | Invalid nutritional data | Reject calculation and log the issue |
| AI Agent | Invalid response | Validate or regenerate response |
| PostgreSQL | Connection failure | Return controlled error and log failure |
| Airflow | Task failure | Use task retry and failure monitoring |
| Elasticsearch | Unavailable | Preserve core application functionality |

The main nutrition tracking process should remain usable through manual food input when the Vision AI provider is unavailable.

---

# 12. Architecture Decisions

The following decisions define the initial technical direction.

| ID | Architecture Decision | Reason |
|---|---|---|
| ADR-01 | Use Modular Monolith architecture | Reduce initial development complexity. |
| ADR-02 | Use FastAPI for backend | Provide structured API communication. |
| ADR-03 | Use Streamlit for frontend | Accelerate MVP development. |
| ADR-04 | Use PostgreSQL for application data | Support structured relational data. |
| ADR-05 | Use a provider-independent, vision-capable AI component for food recognition | Avoid committing to a specific model before evaluation. |
| ADR-06 | Use a separate Nutrition Engine | Ensure reproducible nutritional calculations. |
| ADR-07 | Use provider abstraction for AI integrations | Allow model and provider selection to remain open. |
| ADR-08 | Use Airflow for scheduled data workflows | Separate batch processing from real-time requests. |
| ADR-09 | Use Elasticsearch and Kibana for observability | Support log monitoring and analysis. |
| ADR-10 | Use Docker Compose for deployment | Simplify multi-service management. |

---

# 13. Future Architecture Improvements

Potential improvements include:

- Dedicated mobile application.

- Advanced computer vision for food segmentation.

- Improved portion estimation.

- Additional nutrition data providers.

- Professional nutrition monitoring dashboard.

- Background task processing.

- Production-grade object storage.

- Advanced authentication and access controls.

- Separate services if future scaling requirements justify it.

The initial implementation should prioritize a functional and maintainable application rather than introducing unnecessary infrastructure complexity.

---

# 14. Conclusion

The NutriCare AI system architecture integrates application development, AI capabilities, nutritional calculations, data management, workflow orchestration, and observability.

The architecture establishes clear responsibilities for each component:

- **Streamlit:** User interaction.

- **FastAPI:** Application communication and orchestration.

- **Vision AI:** Food identification.

- **Portion Estimation:** Food quantity estimation.

- **Nutrition Engine:** Nutritional calculations.

- **PostgreSQL:** Structured data storage.

- **AI Nutrition Agent:** Nutritional explanations and consultation.

- **Apache Airflow:** Scheduled data workflows.

- **Elasticsearch and Kibana:** Application log monitoring.

- **Docker:** Application and infrastructure deployment.

The architecture is designed to support an initial MVP while retaining room for future development.

---

**End of System Architecture**

*NutriCare AI — Eat Smart, Live Healthy, Powered by AI.**
