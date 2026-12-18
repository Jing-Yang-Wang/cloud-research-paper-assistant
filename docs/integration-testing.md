# Integration Testing Report

## 1. Testing Objectives

The purpose of integration testing is to verify that the cloud infrastructure, frontend, backend, document storage, RAG pipeline and external AI service operate together as a functional system.

The primary objectives are to verify:

- AWS infrastructure provisioning and connectivity.
- Secure access to AWS resources.
- PDF upload and persistent storage.
- Document processing and vector indexing.
- AI-generated answers using retrieved document context.
- Source reference presentation.
- End-to-end application functionality.

## 2. Test Environment

| Component | Configuration |
|---|---|
| Local development environment | macOS |
| Cloud provider | Amazon Web Services |
| AWS region | us-east-2 |
| Compute | Amazon EC2 t3.small |
| Operating system | Ubuntu 22.04 LTS |
| CPU architecture | x86_64 |
| Memory | 2 GB RAM and 2 GB swap |
| Persistent storage | 20 GB encrypted gp3 EBS |
| Object storage | Amazon S3 |
| Backend | Python 3.11 and FastAPI |
| Reverse proxy | Nginx |
| Vector database | ChromaDB |
| Metadata database | SQLite |
| Embedding model | all-MiniLM-L6-v2 |
| AI service | Google Gemini API |
| Application access | AWS SSM port forwarding |
| Primary browser | Safari |
| Infrastructure management | Terraform |

## 3. Testing Methodology

Testing was conducted incrementally across three stages:

1. Local backend integration with Amazon S3.
2. Backend deployment and infrastructure integration on EC2.
3. Full end-to-end testing through the browser-based frontend.

Both command-line requests and browser interactions were used to verify application behavior.

The real backend was used during integration testing, as confirmed by API responses containing `"mock": false`.

## 4. Infrastructure and Security Testing

| Test ID | Test Case | Observed Result | Status |
|---|---|---|---|
| INF-01 | Terraform initialization and validation | Provider initialized and configuration validated | PASS |
| INF-02 | Terraform infrastructure provisioning | Required AWS resources created successfully | PASS |
| INF-03 | AWS authentication | AWS CLI and Python SDK authentication succeeded | PASS |
| INF-04 | S3 public access protection | All four Block Public Access settings enabled | PASS |
| INF-05 | S3 server-side encryption | AES-256 encryption verified | PASS |
| INF-06 | EC2 instance deployment | Instance launched and reached running state | PASS |
| INF-07 | EC2 remote administration | SSM Session Manager connection established | PASS |
| INF-08 | EC2 IAM role integration | Backend accessed S3 without static AWS credentials | PASS |
| INF-09 | Secure secret retrieval | Gemini API key retrieved from Parameter Store | PASS |
| INF-10 | SSM port forwarding | Local browser connected to the application on EC2 | PASS |

## 5. Amazon S3 Integration Testing

### 5.1 Local SDK Connectivity

The Python backend environment was configured to use the AWS CLI authentication profile.

An additional `botocore[crt]` dependency was installed locally to support the AWS login credential provider.

The following operations were successfully verified:

- AWS identity retrieval through STS.
- S3 bucket accessibility.
- Test object upload.
- Test object download.
- Downloaded content verification.
- Server-side encryption verification.
- Test object deletion.

### 5.2 Local Backend PDF Upload

The real FastAPI backend was started locally with Amazon S3 configured as its storage provider.

A generated single-page PDF was uploaded through the document API.

Observed results:

| Metric | Result |
|---|---|
| Document status | ready |
| Page count | 1 |
| Chunk count | 1 |
| Stored object size | 1,506 bytes |
| Content type | application/pdf |
| Server-side encryption | AES256 |
| Mock mode | false |

The original PDF was successfully stored in the configured S3 bucket.

### 5.3 EC2 Backend PDF Upload

A separate single-page test PDF containing information about EC2, S3 and Terraform was generated on the EC2 instance.

The PDF was uploaded through the deployed backend.

Observed results:

| Metric | Result |
|---|---|
| Document status | ready |
| Page count | 1 |
| Chunk count | 1 |
| Stored object size | 967 bytes |
| Content type | application/pdf |
| Server-side encryption | AES256 |
| Mock mode | false |

The test confirmed that the EC2 instance role provided the required S3 access without storing AWS access keys on the server.

## 6. Backend API Testing

### 6.1 Health Endpoint

Request:

```http
GET /api/health
```

Observed response:

```json
{
  "status": "ok",
  "mock": false,
  "version": "0.1.0"
}
```

Result: PASS

### 6.2 Document Upload Endpoint

Request:

```http
POST /api/documents
```

The request uses multipart form data containing a PDF file.

The backend accepted the document, returned a document identifier and processed the PDF asynchronously.

Result: PASS

### 6.3 Document Status Endpoint

Request:

```http
GET /api/documents/{document_id}
```

The document transitioned from processing to ready.

The response included the document identifier, processing status, page count and chunk count.

Result: PASS

### 6.4 Question Answering Endpoint

Request:

```http
POST /api/ask
```

Example question:

```json
{
  "document_id": "TEST_DOCUMENT_ID",
  "question": "What is Amazon S3 used for according to the document?"
}
```

Observed answer:

> According to the document, Amazon S3 is used to provide durable object storage [p. 1].

The response included a source reference from page 1 and confirmed that mock mode was disabled.

Result: PASS

## 7. Service Management and Reverse Proxy Testing

| Test ID | Test Case | Observed Result | Status |
|---|---|---|---|
| SVC-01 | Systemd backend service | Backend service became active | PASS |
| SVC-02 | Automatic startup configuration | Backend service reported enabled | PASS |
| SVC-03 | Backend service restart | Backend restarted successfully | PASS |
| SVC-04 | Nginx configuration validation | Configuration syntax test succeeded | PASS |
| SVC-05 | Static frontend delivery | Nginx returned the frontend HTML | PASS |
| SVC-06 | API reverse proxy | Health endpoint accessible through Nginx | PASS |
| SVC-07 | Runtime secret injection | Startup script loaded the Gemini API key | PASS |
| SVC-08 | Full EC2 reboot recovery | Not yet tested | NOT TESTED |

The backend and Nginx services are configured to start automatically. However, full application recovery after an EC2 reboot has not yet been independently verified.

## 8. Frontend Integration Testing

The frontend was deployed to the Nginx website directory and accessed through SSM port forwarding.

Application URL:

```text
http://127.0.0.1:8080/
```

| Test ID | Test Case | Observed Result | Status |
|---|---|---|---|
| UI-01 | Frontend page loading | HTML, CSS and JavaScript loaded successfully | PASS |
| UI-02 | Backend health indicator | Online status displayed | PASS |
| UI-03 | PDF file selection | PDF could be selected through the browser | PASS |
| UI-04 | PDF upload | Valid test documents uploaded successfully | PASS |
| UI-05 | Processing status | Document status updated to ready | PASS |
| UI-06 | Document metadata | Page count and chunk count displayed | PASS |
| UI-07 | Question submission | Questions successfully submitted to the backend | PASS |
| UI-08 | AI answer display | Real Gemini-generated answers displayed | PASS |
| UI-09 | Source reference display | Source cards displayed with page numbers and relevance scores | PASS |
| UI-10 | Basic Markdown rendering | Bold text and inline code rendered correctly | PASS |
| UI-11 | JavaScript cache invalidation | Updated script loaded after resource version change | PASS |
| UI-12 | Cross-browser compatibility | Safari succeeded; intermittent Chrome issues observed | PARTIAL |

## 9. Multi-Page Document Testing

### 9.1 Test Document

A three-page academic system design report was used to evaluate the application with a more realistic document.

The report describes the FlightInsight AI system and its database architecture.

| Metric | Result |
|---|---|
| File size | Approximately 1.70 MB |
| Page count | 3 |
| Generated chunks | 4 |
| Processing status | ready |
| Upload method | Browser frontend |
| AI service | Real Gemini API |

The document was successfully uploaded, processed and made available for question answering.

### 9.2 Cross-Page Question Answering

Test question:

> How does FlightInsight AI use Azure SQL Database and Azure Cosmos DB, and what are their respective roles in the system?

The application retrieved relevant text chunks from multiple pages and generated an answer describing the responsibilities of the two database services.

The answer identified structured relational data storage and the document and graph database roles described in the report.

The frontend displayed four retrieved source references.

Observed retrieval scores from one test run:

| Source Page | Relevance Score |
|---|---|
| Page 1 | 71.8% |
| Page 2 | 58.2% |
| Page 1 | 56.7% |
| Page 3 | 49.2% |

These scores represent retrieval relevance rather than probabilities of answer correctness.

Result: PASS for cross-page retrieval and answer generation.

Citation accuracy is evaluated separately because some generated page references were incorrect.

## 10. Out-of-Context Question Testing

An additional test evaluated the system's behavior when the requested information was not present in the uploaded document.

Test question:

> What is the total monthly operating cost of FlightInsight AI in US dollars?

Observed behavior:

The application indicated that the provided document excerpts did not contain sufficient information to determine the requested monthly operating cost.

The answer did not invent a specific dollar amount.

Result: PASS for this individual test case.

This result demonstrates appropriate behavior in one out-of-context scenario. It does not establish that the system is free from hallucinations in all cases.

## 11. Issues Identified During Testing

### 11.1 AWS SDK Authentication Dependency

Issue:

The local Python environment initially failed to authenticate using the AWS login credential provider.

Resolution:

Install the additional dependency:

```bash
python -m pip install "botocore[crt]"
```

AWS SDK authentication succeeded after installation.

Status: RESOLVED

### 11.2 Gemini API Key Configuration

Issue:

The initial Parameter Store value was not a valid API key and caused an authentication-related request error.

Resolution:

Replace the incorrect parameter value with the valid API key and restart the backend service.

Real AI question answering succeeded afterward.

Status: RESOLVED

### 11.3 PDF Upload Timeout

Issue:

An early browser upload attempt returned HTTP 408 in the Nginx access log.

Subsequent uploads of both a small generated PDF and a larger multi-page academic PDF succeeded.

The original timeout could not be conclusively reproduced or diagnosed.

Status: OPEN — intermittent issue

### 11.4 Chrome Connectivity

Issue:

Chrome intermittently returned an unexpected 404 response when accessing the application through localhost port forwarding.

Command-line requests returned HTTP 200, and Safari successfully accessed the same application.

The underlying cause has not been confirmed.

Workaround:

Use Safari for the current demonstration and verify connectivity with curl when necessary.

Status: WORKAROUND AVAILABLE

### 11.5 Markdown Formatting

Issue:

AI-generated answers initially displayed raw Markdown formatting symbols.

Resolution:

Implement basic Markdown rendering using safe DOM operations.

Supported formatting includes:

- Bold text.
- Inline code.
- Line breaks.

A JavaScript resource version was added to prevent stale browser caching.

Status: RESOLVED for supported formatting

### 11.6 Incorrect AI Page Citations

Issue:

During multi-page testing, the AI occasionally generated a reference to page 4 even though the uploaded document contained only three pages.

The structured source cards continued to display retrieved document page numbers.

The issue may involve confusion between retrieved chunk identifiers and actual document page numbers. Further backend investigation is required.

Status: OPEN

### 11.7 Answer Grounding Accuracy

Issue:

Some generated statements did not fully preserve the distinction between implemented and planned features described in the test document.

The system successfully retrieved relevant context, but answer generation accuracy requires additional evaluation.

Status: OPEN

## 12. End-to-End Workflow Verification

The following complete workflow was successfully demonstrated:

```text
User opens the application
          |
          v
Frontend checks backend health
          |
          v
User uploads a PDF
          |
          v
Nginx forwards the request
          |
          v
FastAPI stores the PDF in S3
          |
          v
PDF extraction and chunking
          |
          v
Embedding generation and vector indexing
          |
          v
Document becomes ready
          |
          v
User submits a question
          |
          v
Relevant document chunks are retrieved
          |
          v
Gemini generates an answer
          |
          v
Frontend displays answer and sources
```

All major components participated in the successful end-to-end workflow.

## 13. Testing Limitations

The current integration testing focuses on functional verification of the academic MVP.

The following areas have not been comprehensively evaluated:

- Concurrent multi-user workloads.
- Maximum-size PDF uploads.
- Large-scale document collections.
- Sustained performance and load testing.
- Full EC2 reboot recovery.
- Disaster recovery and database restoration.
- Automated deployment to a new environment.
- Comprehensive browser compatibility.
- Systematic hallucination and citation accuracy evaluation.
- Application-level authentication and authorization.
- Formal security and penetration testing.

These limitations should be considered when interpreting the test results.

## 14. Conclusion

Integration testing confirmed that the Cloud Research Paper Assistant operates as a functional cloud-hosted academic MVP.

The deployed system successfully integrates Terraform-managed AWS infrastructure, Amazon S3, EC2, IAM, Systems Manager, Nginx, FastAPI, ChromaDB, SQLite and the Google Gemini API.

Both single-page and multi-page PDF documents were successfully processed. The application demonstrated real AI question answering, cross-page retrieval and source reference presentation.

The primary end-to-end workflow is operational and suitable for a controlled course demonstration.

Further improvements are required in citation accuracy, browser compatibility, deployment automation, scalability and production-level reliability.

## 15. Final Integration and Release Validation

**Test Date:** December 4, 2026

**Test Environment:** Final integrated application, local macOS development environment, and AWS EC2 deployment in us-east-2.

### 15.1 Repository Integration

The backend, frontend, cloud infrastructure, deployment configurations, and project documentation were successfully combined into the integration branch.

A separate Git worktree was created to validate the integrated project without affecting the existing development environment, local runtime data, or Terraform state.

The repository ignore rules were reviewed to ensure that sensitive configuration files, virtual environments, runtime data, and Terraform state files are excluded from normal Git tracking.

### 15.2 Dependency Compatibility and Reproducibility

Initial automated testing in a newly created Python 3.11.18 virtual environment produced the following results:

- 42 tests passed.
- 24 tests failed.

The failures were traced to an incompatibility between FastAPI and newer OpenTelemetry dependencies.

The local dependency versions were compared against the working EC2 environment. Seven OpenTelemetry dependencies were pinned in `backend/requirements.txt` to match the tested cloud environment.

After applying the dependency corrections:

- All 66 automated tests passed.
- Python dependency consistency checks passed.
- Installation and testing were repeated in a separate clean virtual environment.
- All 66 tests passed again.

The remaining deprecation warnings did not prevent successful test execution.

This verifies reproducibility of the tested backend installation, although the complete transitive dependency tree is not locked.

### 15.3 Terraform Configuration Validation

The integrated Terraform configuration was validated independently of the existing infrastructure state.

The following checks were completed successfully:

- Terraform provider initialization.
- Recursive Terraform formatting verification.
- Terraform configuration validation.

The AWS provider version was 6.74.0.

No infrastructure changes were applied from the integration worktree.

### 15.4 EC2 Stop and Start Recovery

The existing EC2 instance was stopped and subsequently started.

After startup:

- EC2 instance status checks passed.
- The FastAPI backend service was active.
- The Nginx service was active.
- The backend health endpoint responded successfully.
- The application was accessible through Systems Manager port forwarding.
- The backend continued operating in non-mock mode.

A previously processed document remained available for question answering without requiring another upload.

The corresponding PDF object was also verified in Amazon S3, including its server-side encryption metadata.

These results confirm service recovery and data persistence across the tested EC2 stop/start cycle. A separate full operating system reboot test was not performed.

### 15.5 Team Integration Testing

Both team members accessed the deployed application from separate computers.

A temporary HTTP ingress rule restricted to the team's shared public IPv4 address was configured through Terraform.

The team successfully accessed the same EC2-hosted application. Single-page document processing and question answering were verified, and successful multi-page testing was reported by the backend developer.

The temporary HTTP configuration is intended only for controlled team testing and demonstration. It does not provide production-level authentication or encrypted HTTP communication.

### 15.6 Cloud Deployment Consistency

SHA256 checksums were calculated for the integrated application source files and compared against the corresponding files deployed on EC2.

| Component | Files Verified | Result |
|---|---:|---|
| Backend Python source files | 11 | MATCH |
| Frontend HTML | 1 | MATCH |
| Frontend CSS | 1 | MATCH |
| Frontend JavaScript | 1 | MATCH |
| Total | 14 | MATCH |

All 14 application source files matched exactly.

The seven pinned OpenTelemetry dependency versions also matched the versions installed in the working EC2 environment.

A complete application redeployment was therefore unnecessary for the verified source files and dependency changes.

This verification did not include every server configuration file or transitive dependency.

### 15.7 Final End-to-End Testing

A final end-to-end test was performed using `cloud-test-paper.pdf`.

The following question was submitted through the web interface:

> What are the roles of Amazon S3, Amazon EC2, Terraform, and ChromaDB in this project?

The generated answer correctly identified the responsibilities of all four components:

- Amazon S3 provides object storage for uploaded PDF files.
- Amazon EC2 hosts the application frontend and backend.
- Terraform automates cloud infrastructure provisioning.
- ChromaDB stores document embeddings for semantic retrieval.

All generated citations correctly referenced page 1 of the test document.

The structured source reference displayed the relevant document text, the correct page number, and a relevance score of 47.9%.

The relevance score represents retrieval relevance rather than answer accuracy.

### 15.8 Final Validation Summary

| Test Scenario | Result |
|---|---|
| Repository integration | PASS |
| Backend automated testing | PASS — 66/66 |
| Clean environment installation | PASS |
| Dependency compatibility verification | PASS |
| Terraform initialization | PASS |
| Terraform formatting verification | PASS |
| Terraform configuration validation | PASS |
| EC2 stop/start recovery | PASS |
| Backend and Nginx service recovery | PASS |
| Existing document persistence | PASS |
| S3 object verification | PASS |
| Team cross-device access | PASS |
| Cloud source code consistency | PASS — 14/14 |
| Final PDF processing workflow | PASS |
| Final RAG question answering | PASS |
| Citation accuracy for final test document | PASS |

### 15.9 Remaining Limitations

The final integration results demonstrate that the primary application workflow is operational.

However, the following limitations remain:

- AI-generated page citations may occasionally be inaccurate for multi-page documents.
- Answer grounding requires further systematic evaluation.
- The application uses a single EC2 instance without high availability.
- ChromaDB and SQLite depend on local persistent storage.
- Application deployment still includes manual configuration steps.
- Application-level authentication and HTTPS are not implemented.
- Large-scale workloads and concurrent multi-user performance have not been comprehensively evaluated.

Successful citation generation in the final single-page test does not establish that the previously identified multi-page citation issue has been resolved.

### 15.10 Final Integration Conclusion

The Cloud Research Paper Assistant successfully passed the final integration and functional validation performed on December 4, 2026.

The application demonstrates the successful integration of cloud infrastructure, object storage, AI-powered document processing, semantic retrieval, and a web-based user interface.

The verified system is suitable for a controlled academic project demonstration, subject to the documented limitations.

## 16. Final Reranker Integration and Cloud Validation

**Date:** December 17, 2026

Following the initial cloud integration completed on December 4, 2026, a local Cross-Encoder reranker was introduced to improve document retrieval relevance before answer generation.

The updated application was deployed and evaluated on the existing AWS EC2 infrastructure.

### 16.1 Reranker Integration

The reranker uses the multilingual `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` model with ONNX Runtime for local CPU-based inference.

The updated retrieval workflow consists of:

1. Retrieving the top 10 candidate chunks from ChromaDB by default.
2. Evaluating candidate relevance using the Cross-Encoder reranker.
3. Selecting the top four ranked chunks by default.
4. Providing the selected context to Google Gemini.
5. Returning the generated answer and structured source references.

If the reranker is unavailable or encounters an inference error, the application falls back to the original vector retrieval order.

The frontend displays reranker relevance scores when available and vector similarity scores otherwise.

These scores represent retrieval relevance rather than calibrated probabilities of answer correctness.

### 16.2 Backend Testing and Dependency Compatibility

The updated backend dependencies were installed in the local Python environment.

Dependency compatibility was verified using:

    python -m pip check

The complete backend test suite was executed using:

    python -m pytest -q

| Validation Item | Result |
|---|---|
| Local dependency compatibility | PASS |
| Backend automated tests | 81/81 PASS |
| Failed tests | 0 |
| Test warnings | 5 |
| Test execution time | 6.36 seconds |

The automated test suite increased from 66 to 81 tests following the reranker integration.

Dependency compatibility was also verified in the existing EC2 Python environment.

### 16.3 AWS Cloud Deployment

The updated backend and frontend were packaged locally and transferred to EC2 through the private Amazon S3 deployment bucket.

The deployment process included:

- Backing up the existing backend and frontend files.
- Uploading updated application archives to Amazon S3.
- Downloading the deployment archives using the EC2 instance role.
- Updating the backend source files and dependency manifest.
- Verifying Python dependency compatibility.
- Restarting the backend systemd service.
- Updating the frontend files served by Nginx.
- Verifying application health and browser accessibility.

The existing environment configuration, persistent document data, and secret management configuration were preserved.

Both the backend and Nginx services remained operational during subsequent application testing.

The backend health endpoint returned:

    {"status":"ok","mock":false,"version":"0.1.0"}

No changes to the Terraform infrastructure or EC2 instance type were required.

### 16.4 Cloud Resource Observations

The reranker was deployed on the existing t3.small EC2 instance with approximately 2 GiB of RAM, 2 GiB of configured swap, and a 20 GiB EBS volume.

| Resource | Before Update | After Reranker Startup | During Subsequent Testing |
|---|---:|---:|---:|
| Used system memory | 330 MiB | 1.1 GiB | 1.5 GiB |
| Available memory | 1.4 GiB | 597 MiB | 207 MiB |
| Swap usage | 0 | 0 | 1.0 MiB |

Additional observations:

- Reranker model cache: approximately 466 MiB.
- EBS utilization increased from approximately 29% to 32% after deployment.
- Backend service memory usage was approximately 1.35 GiB during a subsequent observation.
- The backend service reported zero automatic restarts at the time of inspection.

The existing EC2 instance successfully supported the tested single-user workflow without an infrastructure upgrade.

However, the reranker introduced additional resource requirements and reduced available memory headroom.

These measurements are point-in-time observations rather than peak resource measurements or controlled performance benchmarks.

### 16.5 End-to-End Demonstration Testing

The deployed application was accessed through AWS Systems Manager port forwarding.

A synthetic five-page research report was uploaded and processed through the web interface.

Four representative questions were selected for the recorded final demonstration.

| Test Question | Expected Information | Top Source Reranker Score | Result |
|---|---|---:|---|
| Which AWS service is used to store the original uploaded PDF files? | Amazon S3 | 99.8% | PASS |
| Where is the Gemini API key stored, and how is it retrieved by the backend? | Parameter Store SecureString, retrieved during backend startup | 99.3% | PASS |
| How many backend tests initially failed, and how did the team resolve the issue? | 24 failures resolved through OpenTelemetry dependency compatibility fixes | 98.5% | PASS |
| What is the exact annual operating cost of this system? | The report does not provide an exact annual operating cost | 2.4% | PASS |

All four selected questions received correct document-grounded answers with appropriate supporting page references.

The numerical testing question also demonstrated an improvement in source ordering: the directly relevant evidence moved from the second position in the previous vector retrieval results to the first position after reranking.

The annual operating cost question demonstrated that the application could correctly identify an explicit statement that the requested information was not provided, even when the reranker relevance score was relatively low.

The selected demonstration results do not represent a comprehensive accuracy evaluation.

Additional exploratory questions revealed limitations in broad architectural summarization and AI-generated page citations.

### 16.6 Final Deployment Consistency

SHA-256 checksums were calculated for the local application files and compared against the corresponding deployed files on AWS EC2.

| Component | Files Verified | Result |
|---|---:|---|
| Backend Python source files | 12 | MATCH |
| Frontend HTML | 1 | MATCH |
| Frontend CSS | 1 | MATCH |
| Frontend JavaScript | 1 | MATCH |
| Application source files subtotal | 15 | MATCH |
| Backend requirements.txt | 1 | MATCH |
| Total verified files | 16 | MATCH |

All 15 application source files and the backend dependency manifest matched exactly between the local project and the deployed EC2 application.

This verification confirms file-level deployment consistency for the specified files.

It does not establish complete equivalence of every server configuration, runtime dependency, model artifact, or operating system component.

### 16.7 Final Validation Summary

| Test Scenario | Result |
|---|---|
| Backend automated testing | PASS - 81/81 |
| Local dependency compatibility | PASS |
| EC2 dependency compatibility | PASS |
| Reranker cloud deployment | PASS |
| Backend service health | PASS |
| Nginx service health | PASS |
| PDF upload and processing | PASS |
| Reranker-enabled question answering | PASS |
| Frontend reranker score presentation | PASS |
| Application source code consistency | PASS - 15/15 |
| Backend dependency manifest consistency | PASS - 1/1 |
| Selected final demonstration questions | PASS - 4/4 |

### 16.8 Engineering Trade-offs and Remaining Limitations

The local ONNX-based reranker was successfully integrated without requiring a GPU instance or additional cloud infrastructure.

This approach preserves the simplicity of the existing academic MVP architecture while introducing a second-stage relevance evaluation mechanism.

The following limitations remain:

- Reranker relevance scores are not calibrated probabilities of answer correctness.
- Low relevance scores do not necessarily indicate that an answer is incorrect.
- Broad questions may require evidence distributed across more document chunks.
- AI-generated page citations may occasionally be inaccurate.
- The reranker increases local computational and memory requirements.
- Available memory headroom on the current EC2 instance is limited.
- Retrieval accuracy and latency have not been systematically benchmarked.
- Concurrent multi-user workloads have not been comprehensively evaluated.
- The application remains a single-instance academic MVP without production-level authentication, HTTPS, or high availability.

### 16.9 Final Project Conclusion

The final Cloud Research Paper Assistant successfully integrates AWS cloud infrastructure, Terraform-managed resources, PDF processing, semantic retrieval, local Cross-Encoder reranking, Google Gemini answer generation, and a browser-based user interface.

The December 17 validation confirmed 81 passing backend tests, exact consistency across 15 application source files and one dependency manifest, and successful completion of four selected end-to-end demonstration questions.

The project demonstrates a functional cloud-based research assistant and an iterative engineering process involving implementation, deployment, testing, troubleshooting, and refinement.

The final application is suitable for controlled academic demonstrations, subject to the documented limitations.