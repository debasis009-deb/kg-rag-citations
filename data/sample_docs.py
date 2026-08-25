"""Sample documents for knowledge graph ingestion.

First two are the upstream repo's samples; the third is ours (healthcare AI)
so the demo has domain overlap with the portfolio.
"""

SAMPLE_DOCS = {
    "AI Research Paper": """
GraphRAG is a technique developed by Microsoft Research that combines knowledge graphs
with retrieval-augmented generation. Unlike traditional RAG which uses vector similarity,
GraphRAG builds a structured knowledge graph from documents, enabling multi-hop reasoning.
The technique was introduced by researchers including Darren Edge and Ha Trinh.
GraphRAG excels at answering complex questions that require connecting information
from multiple sources, such as "What are the relationships between different research projects?"
""",
    "Company Report": """
Acme Corp was founded in 2020 by Jane Smith and John Doe in San Francisco.
The company develops AI-powered analytics tools for enterprise customers.
Their flagship product, DataSense, uses machine learning to analyze business data.
Jane Smith previously worked at Google as a senior engineer on the TensorFlow team.
John Doe was a co-founder of StartupX, which was acquired by Microsoft in 2019.
Acme Corp raised $50 million in Series B funding led by Sequoia Capital.
""",
    "Healthcare AI Report": """
MediCore is an AI-assisted triage platform built by NovaHealth, a digital health startup
founded by Dr. Priya Raman in Bengaluru. The platform uses a clinical language model to
prioritize emergency-room cases from patient intake forms.
NovaHealth partnered with Apollo Hospitals in 2024 to deploy MediCore across twelve cities.
The system was evaluated in a six-month study led by Dr. Arjun Mehta, which reported a
thirty percent reduction in average triage time. MediCore runs on NVIDIA GPUs and uses a
retrieval layer backed by a vector database similar to FAISS.
""",
}
