# NutriCare AI — Project Overview

**Project Name:** NutriCare AI  
**Project Category:** Artificial Intelligence, Health Technology, Personalized Nutrition  
**Project Status:** Planning / Initial Development  
**Version:** 0.1  
**Repository:** Nutricare_AI

---

## 1. Project Description

NutriCare AI is an AI-powered personalized nutrition monitoring application that identifies food through images, estimates calorie and nutrient intake, tracks daily nutritional targets, and provides personalized nutrition insights through an AI assistant.

The application combines multimodal AI, computer vision, nutrition analytics, and personalized user profiling to help individuals understand and monitor their daily food consumption.

NutriCare AI is designed to simplify nutrition tracking by allowing users to capture food images, confirm food identification, estimate portion sizes, and automatically calculate nutritional intake.

The system also supports personalized nutrition targets based on general user profiles, recommendations from nutrition professionals, and relevant medical information.

## 2. Background

Monitoring daily nutritional intake is an important part of maintaining a healthy lifestyle. However, manually recording food consumption and calculating nutritional values can be inconvenient and time-consuming.

Several challenges commonly occur:

- Users have difficulty identifying the nutritional composition of their meals.
- Manual calorie tracking requires users to search for food information individually.
- Estimating food portions is difficult without measurement tools.
- General nutrition recommendations may not reflect individual needs.
- Users may have difficulty understanding whether their daily food consumption meets their nutritional targets.

Advances in artificial intelligence and computer vision provide opportunities to simplify these processes.

NutriCare AI aims to address these challenges through an integrated system that combines food recognition, nutritional calculation, personalized tracking, and AI-assisted consultation.

## 3. Problem Statement

NutriCare AI addresses the following problems:

1. How can users identify food items from images without manually searching for each food?
2. How can nutritional intake be estimated based on identified food and portion sizes?
3. How can daily nutritional intake be compared with individual nutritional targets?
4. How can user profiles and relevant health information support personalized nutrition monitoring?
5. How can an AI assistant help users understand their nutritional condition and make more informed dietary decisions?

## 4. Project Objectives

The main objectives of NutriCare AI are:

1. Develop an AI-powered food recognition system using multimodal AI models.
2. Simplify food logging through image-based food identification.
3. Estimate food portion sizes and calculate nutritional intake.
4. Develop a Nutrition Engine for calculating calories and selected nutrients.
5. Provide personalized nutritional targets based on user information and appropriate recommendations.
6. Monitor daily nutritional intake and compare it with individual targets.
7. Integrate an AI Nutrition Assistant to provide nutritional explanations and recommendations.
8. Provide a dashboard for visualizing daily and historical nutritional consumption.

## 5. Target Users

NutriCare AI is intended for several user groups.

| User Group | Needs |
|---|---|
| General Users | Monitor daily food consumption and nutritional intake. |
| Health-Conscious Individuals | Track nutritional targets and eating patterns. |
| Individuals Following a Diet Plan | Monitor compliance with recommended nutritional targets. |
| Users with Medical Considerations | Monitor dietary intake based on targets established with healthcare professionals. |

The application is designed for general nutritional monitoring and does not replace professional medical assessment.

## 6. Core Features

### 6.1 User Profile Management

Users can create and manage personal profiles containing:

- Age
- Gender
- Height
- Weight
- Physical activity level
- Nutrition goals
- Relevant health information (optional)

### 6.2 Food Image Recognition

Users can upload or capture food images.

The system uses a multimodal Vision AI model to:

- Identify food items.
- Recognize multiple food items in an image where possible.
- Return predicted food names.
- Provide identification confidence when supported by the model.

Users must be able to review and confirm the identification results before nutritional calculations are recorded.

### 6.3 Portion Estimation

The system estimates the quantity of identified food.

Possible approaches include:

- Image-based portion estimation.
- User-provided portion information.
- Manual weight input in grams.
- Standard serving-size selection.

Because image-based portion estimation has limitations, users should be able to correct estimated quantities.

### 6.4 Nutrition Calculation

The Nutrition Engine calculates nutritional intake using a structured nutrition database.

Initial nutritional indicators:

| Nutritional Parameter | Unit |
|---|---|
| Calories | kcal |
| Carbohydrates | gram |
| Fiber | gram |
| Fat | gram |

Additional nutritional indicators may be introduced in future development.

Nutritional calculations must use database references rather than relying exclusively on values generated by an LLM.

### 6.5 Personalized Nutrition Targets

The system supports three approaches to establishing nutritional targets:

**A. General User Profile**

Users provide basic information such as age, gender, height, weight, activity level, and nutrition goals.

The system estimates general nutritional requirements using appropriate calculation methods.

**B. Professional Recommendations**

Users can manually enter nutritional targets provided by a qualified doctor or nutrition professional.

**C. Medical Check-Up Integration**

Users may provide relevant medical check-up documents or laboratory results.

The system can assist in extracting and organizing information from these documents. However, laboratory results alone should not automatically determine personalized dietary targets.

Medical interpretation and medically relevant nutritional targets require appropriate professional assessment and validation.

### 6.6 Daily Nutrition Tracking

The application tracks nutritional consumption based on recorded meals.

Users can monitor:

- Total daily calorie intake.
- Total carbohydrate intake.
- Total fiber intake.
- Total fat intake.
- Percentage of nutritional target achieved.
- Remaining daily nutritional targets.

### 6.7 AI Nutrition Assistant

The AI Agent acts as a conversational nutrition assistant.

Its responsibilities include:

- Explaining nutritional information.
- Interpreting daily intake summaries.
- Comparing actual intake with nutritional targets.
- Identifying consumption patterns.
- Providing general nutritional suggestions.
- Answering questions about food and nutrition.

The AI Agent must use structured nutritional data from the Nutrition Engine and must not independently invent nutritional values or diagnose medical conditions.

---

## 7. System Workflow

The general NutriCare AI workflow is illustrated below:

```text
                  USER
                    |
                    v
              USER PROFILE
                    |
                    v
           NUTRITION TARGET
                    |
                    |
                    v
             FOOD INPUT
                    |
             +------+------+
             |             |
             v             v
         FOOD IMAGE    MANUAL INPUT
             |
             v
        VISION AI MODEL
             |
             v
       FOOD IDENTIFICATION
             |
             v
       USER CONFIRMATION
             |
             v
       PORTION ESTIMATION
             |
             v
       NUTRITION DATABASE
             |
             v
        NUTRITION ENGINE
             |
             v
       DAILY NUTRITION INTAKE
             |
             v
       TARGET COMPARISON
             |
             v
       NUTRITION ANALYSIS
             |
             v
       AI NUTRITION AGENT
             |
             v
           DASHBOARD
```

## 8. Technology Stack

The following technologies are proposed for the initial development.

| Component | Proposed Technology | Purpose |
|---|---|---|
| Programming Language | Python | Main application development |
| Frontend | Streamlit | User interface and dashboard |
| Backend | FastAPI | API development and integration |
| Vision AI | Cloudflare Workers AI (Llama 4 Scout) | Food image category suggestions |
| Alternative Vision AI | OpenAI Vision | Alternative image recognition provider |
| AI Agent | Cloudflare Workers AI (Llama 4 Scout) | Nutritional consultation |
| Nutrition Engine | Python, Pandas, NumPy | Nutritional calculations |
| Database | PostgreSQL | Structured application data |
| Data Exploration | Jupyter Notebook | Data analysis and experimentation |
| Containerization | Docker | Application isolation and deployment |
| Orchestration | Apache Airflow | Scheduled data workflows |
| Observability | Elasticsearch and Kibana | Log management and visualization |
| Version Control | Git and GitHub | Source code collaboration |

The technology stack may evolve according to development requirements, performance evaluation, and operational costs.

## 9. Project Scope

### 9.1 Included in Scope

The initial project focuses on:

- User profile management.
- Food image recognition.
- Food identification confirmation.
- Portion estimation.
- Nutritional database integration.
- Calorie and nutrient calculation.
- Personalized nutrition targets.
- Daily nutritional tracking.
- AI-assisted nutritional consultation.
- Dashboard visualization.
- Basic data pipeline and application monitoring.

### 9.2 Outside the Initial Scope

The following capabilities are not primary objectives of the initial version:

- Medical diagnosis.
- Prescription of medical treatments.
- Automatic interpretation of diseases.
- Replacing professional dietitians or doctors.
- Guaranteed accurate nutritional measurements from photographs.
- Continuous integration with medical devices.

These capabilities require additional validation, expertise, regulatory consideration, and potentially clinical evaluation.

## 10. Expected Outcomes

The expected outcomes of NutriCare AI include:

1. A working application for personalized nutrition monitoring.
2. An AI-based food identification feature.
3. A nutritional calculation engine connected to a structured food database.
4. A personalized daily nutrition tracking system.
5. An AI-powered nutrition consultation feature.
6. A documented and maintainable software architecture.
7. A data processing and observability infrastructure.

## 11. Success Criteria

The initial project will be evaluated using the following criteria:

| Area | Success Indicator |
|---|---|
| Food Recognition | Correct identification of supported food categories. |
| Portion Estimation | Users can review and correct estimated quantities. |
| Nutrition Calculation | Nutritional calculations are reproducible and consistent with database references. |
| User Profiling | Users can manage profiles and nutritional targets. |
| Nutrition Tracking | Daily intake can be aggregated and compared with targets. |
| AI Consultation | Responses are grounded in structured nutritional data. |
| Application Reliability | Core application functions operate consistently. |
| Data Security | Sensitive user and health information is handled appropriately. |

Specific quantitative benchmarks will be established during testing and evaluation.

## 12. Limitations and Risks

Potential limitations and risks include:

**Food Recognition Limitations**
- Similar-looking foods may be incorrectly identified.
- Mixed dishes can be difficult to classify.
- Local Indonesian foods may be underrepresented in available models.

**Portion Estimation Limitations**
- A single photograph does not reliably reveal actual food weight.
- Camera angle, distance, and food arrangement affect estimation.
- Cooking methods and ingredients affect nutritional composition.

**Nutrition Data Limitations**
- Different recipes can have different nutritional values.
- Food databases may contain incomplete or inconsistent information.
- Nutritional values depend on preparation methods and serving sizes.

**AI Limitations**
- Vision models can produce incorrect predictions.
- LLMs may generate inaccurate explanations.
- AI recommendations require safeguards and appropriate professional boundaries.

**Privacy and Security Risks**
- Medical documents may contain sensitive personal information.
- API credentials must not be exposed.
- Health-related data must not be unnecessarily included in application logs.

## 13. Development Roadmap

| Phase | Focus | Expected Output |
|---|---|---|
| Phase 1 | Business Understanding | Project requirements and business documentation |
| Phase 2 | System Design | Architecture, database, and API design |
| Phase 3 | Data Preparation | Food and nutrition database |
| Phase 4 | Core Development | Food recognition and Nutrition Engine |
| Phase 5 | AI Integration | AI Nutrition Assistant |
| Phase 6 | Infrastructure | Docker, Airflow, Elasticsearch, and Kibana |
| Phase 7 | Testing and Deployment | Evaluated and deployable application |

## 14. Project Philosophy

NutriCare AI follows several development principles:

1. **Data-Driven:** Nutritional calculations must be based on structured and traceable data.
2. **Personalized:** Nutritional monitoring should account for individual user needs and targets.
3. **Human-in-the-Loop:** Users must be able to verify and correct AI-generated food identification and portion estimates.
4. **Responsible AI:** AI should support nutritional understanding, not replace healthcare professionals.
5. **Modular Architecture:** Each component should have clear responsibilities and be independently maintainable.
6. **Privacy by Design:** Personal and health information must be protected throughout the system lifecycle.

---

**End of Project Overview**

*NutriCare AI — Eat Smart, Live Healthy, Powered by AI.*