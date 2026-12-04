# Cloud Architecture

## 1. Architecture Overview

The Cloud Research Paper Assistant is a cloud-hosted application that enables users to upload PDF documents, ask natural language questions, and receive AI-generated answers with source references.

The system combines AWS cloud infrastructure with a Retrieval-Augmented Generation (RAG) pipeline. Infrastructure is provisioned using Terraform, while the application runs on an Amazon EC2 instance.

## 2. System Architecture

```mermaid
flowchart TD
    U[User Browser] --> SSM[AWS SSM Port Forwarding]

    subgraph AWS["AWS Cloud - us-east-2"]
        subgraph VPC["Virtual Private Cloud"]
            subgraph EC2["Public Subnet - EC2 t3.small"]
                N[Nginx]
                F[HTML / CSS / JavaScript]
                B[FastAPI Backend]
                R[RAG Pipeline]
                C[ChromaDB]
                D[SQLite]
                E[EBS Storage]

                N --> F
                N --> B
                B --> R
                B --> D
                R <--> C
                C --- E
                D --- E
            end
        end

        S3[Amazon S3]
        PS[SSM Parameter Store]
        IAM[IAM Role]
    end

    SSM --> N
    B --> S3
    B --> PS
    IAM -. Access Permissions .-> EC2
    R <--> G[Google Gemini API]
```

## 3. Cloud Components

| Component | Configuration | Responsibility |
|---|---|---|
| Amazon EC2 | t3.small, Ubuntu 22.04, x86_64 | Hosts the frontend and backend |
| Amazon S3 | Private bucket, AES-256 encryption | Stores uploaded PDFs and deployment packages |
| Amazon EBS | 20 GB encrypted gp3 volume | Stores application files, models and databases |
| Amazon VPC | 10.0.0.0/16 | Provides an isolated network environment |
| Public Subnet | 10.0.1.0/24 | Hosts the EC2 instance |
| Internet Gateway | Attached to VPC | Enables external API and service connectivity |
| Security Group | No inbound rules | Restricts direct external access |
| AWS IAM | EC2 instance role | Provides AWS service permissions |
| SSM Parameter Store | SecureString | Securely stores the Gemini API key |
| AWS Systems Manager | Session Manager | Provides remote administration and port forwarding |
| Terraform | Infrastructure as Code | Provisions and manages AWS infrastructure |

## 4. Application Components

### Frontend

The frontend is implemented using native HTML, CSS and JavaScript without additional frontend frameworks.

It provides PDF uploads, document processing status, natural language question submission, AI-generated answers and source references.

Basic Markdown formatting is rendered using safe DOM operations instead of injecting raw HTML.

### Nginx

Nginx serves static frontend files and forwards API requests to the FastAPI backend.

- HTTP port: 80
- Backend address: 127.0.0.1:8000
- Maximum request body size: 25 MB
- Proxy read timeout: 120 seconds

### FastAPI Backend

The Python 3.11 backend manages document uploads, PDF processing, vector retrieval and AI question answering.

Systemd manages the backend service and provides automatic startup and restart-on-failure behavior.

### RAG Pipeline

The RAG pipeline extracts text from PDF documents, divides the text into chunks, generates embeddings and stores them in ChromaDB.

When a user submits a question, relevant text chunks are retrieved and provided to the Gemini API to generate a grounded answer.

SQLite stores document metadata and processing status.

## 5. Data Flow

### Document Upload

1. The user selects and uploads a PDF through the frontend.
2. Nginx forwards the request to FastAPI.
3. The backend stores the original PDF in Amazon S3.
4. PDF text is extracted and divided into chunks.
5. The embedding model converts text chunks into vectors.
6. ChromaDB stores the embeddings and associated metadata.
7. The document status changes to ready.

### Question Answering

1. The user submits a question.
2. The backend generates an embedding for the question.
3. ChromaDB retrieves relevant document chunks.
4. The retrieved context and question are sent to Gemini.
5. Gemini generates an answer based on the supplied context.
6. The backend returns the answer and source references.
7. The frontend displays the results.

## 6. Security Design

The architecture implements the following security controls:

- S3 Block Public Access is enabled.
- Uploaded PDFs are encrypted using AES-256 server-side encryption.
- The EC2 root EBS volume is encrypted.
- EC2 uses an IAM instance role instead of hardcoded AWS credentials.
- Application-specific S3 permissions are restricted to required object paths.
- The Gemini API key is stored in SSM Parameter Store as a SecureString.
- The backend retrieves the API key at startup without storing it in the source code.
- EC2 Instance Metadata Service Version 2 (IMDSv2) is required.
- The security group has no inbound access rules.
- Remote administration and application access use AWS Systems Manager.
- Sensitive environment files and Terraform state files are excluded from Git.

## 7. Architecture Decisions

| Decision | Rationale |
|---|---|
| EC2 instead of Lambda | Supports persistent local databases, embedding models and longer document-processing workloads |
| Single EC2 instance | Reduces deployment complexity and operating costs for the course project |
| S3 for PDF storage | Separates original document storage from application compute resources |
| EBS for local databases | Provides persistent storage for ChromaDB and SQLite |
| Nginx reverse proxy | Provides a unified frontend and API entry point |
| Native JavaScript frontend | Avoids unnecessary framework and build dependencies |
| Terraform | Enables repeatable and version-controlled infrastructure provisioning |
| SSM instead of public SSH | Avoids opening inbound administrative ports |
| Parameter Store | Keeps API credentials separate from application source code |

## 8. Cost Optimization

The architecture is designed for a small-scale academic project with limited cloud resources.

Cost optimization measures include:

- A single t3.small EC2 instance.
- Standard CPU credit mode.
- A 20 GB gp3 EBS volume.
- No NAT Gateway or Application Load Balancer.
- No managed relational database service.
- A monthly AWS budget of $25 for cost monitoring.
- Use of available AWS Free Tier credits and Gemini free-tier access.

Actual costs depend on resource usage, pricing and credit eligibility. AWS Budgets provides monitoring and alerts rather than a hard spending limit.

## 9. Current Limitations

The current implementation is a functional academic MVP rather than a production-ready distributed system.

- The application runs on a single EC2 instance without high availability.
- ChromaDB and SQLite are stored locally on EBS.
- The backend operates with a single application worker.
- Application deployment is partially manual.
- Application access currently requires SSM port forwarding.
- Public HTTPS access and application-level user authentication are not implemented.
- PDF processing focuses on extracted text rather than full visual understanding of diagrams.
- AI-generated answers may contain inaccurate page citations.
- Browser-specific connectivity issues have been observed in Chrome.

These limitations provide opportunities for future improvements in scalability, reliability, security and answer accuracy.