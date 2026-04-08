# Multi-Agent Productivity Assistant 🚀

## Overview

A comprehensive multi-agent AI system built using **Google's ADK (Agent Development Kit)**, **MCP (Model Context Protocol)**, **AlloyDB**, and **Cloud Run**. This system helps users manage tasks, schedules, and information by coordinating multiple specialized AI agents.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     CLOUD RUN (API Server)                      │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐     ┌─────────────────┐                   │
│  │  Root Agent     │────▶│  Coordinator    │                   │
│  │  (Greeter)      │     │  Agent          │                   │
│  └─────────────────┘     └───────┬─────────┘                   │
│                                  │                              │
│         ┌────────────────────────┼────────────────────────┐    │
│         ▼                        ▼                        ▼    │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐ │
│  │ Task Manager │      │  Calendar    │      │    Notes     │ │
│  │    Agent     │      │    Agent     │      │    Agent     │ │
│  └──────┬───────┘      └──────┬───────┘      └──────┬───────┘ │
│         │                     │                     │          │
│         └─────────────────────┼─────────────────────┘          │
│                               ▼                                 │
│                    ┌─────────────────────┐                     │
│                    │    MCP TOOLSETS     │                     │
│                    │ ┌───────┐ ┌───────┐ │                     │
│                    │ │BigQry │ │Google │ │                     │
│                    │ │  MCP  │ │ Maps  │ │                     │
│                    │ └───────┘ └───────┘ │                     │
│                    └─────────────────────┘                     │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                         AlloyDB                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │    Tasks    │  │   Events    │  │   Notes (with Vector    │ │
│  │    Table    │  │   Table     │  │   Embeddings for RAG)   │ │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Key Features

- **🤖 Multi-Agent Coordination**: Primary coordinator agent orchestrating specialized sub-agents
- **📋 Task Management**: Create, update, prioritize, and track tasks
- **📅 Calendar Integration**: Schedule events, set reminders via MCP
- **📝 Notes with Semantic Search**: Store notes with vector embeddings for intelligent retrieval
- **🗄️ AlloyDB Integration**: AI-ready PostgreSQL with in-database intelligence
- **🌐 MCP Protocol**: Standardized tool integration with BigQuery and Google Maps
- **☁️ Cloud Run Deployment**: Scalable, serverless API deployment

## Technology Stack

| Component | Technology |
|-----------|------------|
| AI Framework | Google ADK (Agent Development Kit) |
| LLM | Gemini 3.1 Pro / Gemini 3.0 Flash |
| Tool Protocol | Model Context Protocol (MCP) |
| Database | AlloyDB for PostgreSQL |
| Vector Search | pgvector extension |
| Deployment | Google Cloud Run |
| Container | Docker |

## Project Structure

```
productivity-assistant/
├── agents/
│   ├── __init__.py
│   ├── agent.py              # Main multi-agent orchestration
│   ├── tools.py              # MCP toolsets and custom tools
│   ├── task_agent.py         # Task management sub-agent
│   ├── calendar_agent.py     # Calendar sub-agent
│   └── notes_agent.py        # Notes with RAG sub-agent
├── database/
│   ├── schema.sql            # AlloyDB schema with vector support
│   └── init_db.py            # Database initialization
├── api/
│   └── main.py               # FastAPI REST endpoints
├── setup/
│   ├── setup_env.sh          # Environment setup script
│   ├── setup_alloydb.sh      # AlloyDB setup script
│   └── setup_bigquery.sh     # BigQuery dataset setup
├── .env.example              # Environment variables template
├── requirements.txt          # Python dependencies
├── Dockerfile                # Container configuration
└── README.md                 # This file
```

## Quick Start Guide

Follow the step-by-step instructions in `INSTRUCTIONS.md` for complete GCP setup.

## References

- [Build and deploy an ADK agent on Cloud Run](https://codelabs.developers.google.com/codelabs/production-ready-ai-with-gc/5-deploying-agents/deploy-an-adk-agent-to-cloud-run)
- [Building AI Agents with ADK: The Foundation](https://codelabs.developers.google.com/devsite/codelabs/build-agents-with-adk-foundation)
- [Build a Location Intelligence ADK Agent with MCP servers](https://codelabs.developers.google.com/adk-mcp-bigquery-maps)
- [MCP Toolbox for Databases](https://codelabs.developers.google.com/mcp-toolbox-bigquery-dataset)
- [AlloyDB Quick Setup](https://codelabs.developers.google.com/quick-alloydb-setup)
- [Building a Real-Time App with Gemini 3 Flash & AlloyDB](https://codelabs.developers.google.com/gemini-3-flash-on-alloydb-sustainability-app)

## License

Apache 2.0
