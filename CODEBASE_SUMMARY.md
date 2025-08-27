# LLM Orchestrator - Current Codebase State

*Auto-generated knowledge base for Claude Code session continuity*  
*Current as of: 2025-08-27*

## 🎯 Project Overview

**Pulsifi AI Studio** - AI development platform built with NiceGUI providing:
- **Prompt Playground**: Testing and iteration with model parameter tuning
- **Dataset Generator**: 5-step wizard for cross-join dataset creation from prompt outputs  
- **Cache Manager**: GCP document storage and processing
- **Multi-project Langfuse Integration**: Seamless project switching

## 📁 Current Architecture

```
llm-orchestrator/
├── bases/langfuse_k8s/playground/     # 🚀 Main NiceGUI application
├── components/langfuse_k8s/           # 🧱 Reusable API integrations  
└── projects/                          # 🏗️ Pulumi deployment configs
```

**Deployment**: GCP Cloud Run with Google OAuth authentication

---

## 🚀 Main Application (`bases/langfuse_k8s/playground/`)

### Entry Point & Routing
- **`main.py`**: NiceGUI app entry, routing, OAuth callbacks
- **Routes**: `/playground`, `/dataset-generator`, `/cache`, `/login`, `/health_check`

### Core Services (`core/services/`)

#### 🧪 **`dataset_generator_service.py`** - Cross-join dataset creation
**Key Methods**:
- `validate_prompt_completeness()` - Bulk validation with caching (5 API calls vs 5000)
- `collect_prompt_outputs()` - Cross-join generation using cached traces (0 API calls)
- `generate_new_dataset()` - Export to Langfuse

**Performance**: 99.9% API call reduction through bulk fetching + intelligent caching

#### 📊 **`project_service.py`** - Project management
- `load_prompts_for_project()`, `load_datasets_for_project()`
- `get_langfuse_client_for_project()` - Cached client instances

#### 💾 **`trace_cache_service.py`** - Intelligent trace caching ⚡
**Purpose**: Cache bulk trace fetches to eliminate redundant API calls
**Key Methods**:
- `get_cached_traces()` - Filename-based validation (no file I/O for expiry checks)
- `cache_traces()` - Stores trace metadata + outputs for reuse
- **Cache Format**: `traces_{user_id}_{timestamp}_{cache_hash}.json`
- **Expiry**: 1 hour with auto-cleanup

#### ⚡ **`dataset_service.py`** - Playground dataset testing
- `run_dataset_tests()` - Fixed timestamp issue (single batch run_name)
- Uses optimized `run_name = f"{prompt.name}-{prompt.version}-{batch_timestamp}"`

### Dataset Generator Pages (`ui/pages/`)

#### **`dataset_generator.py`** - 5-Step wizard (REFACTORED)
**Architecture**: Thin orchestrator (508 lines) → delegates to 5 specialized handlers:

1. **`dataset_prompt_handler.py`** (243 lines) - Prompt version management
2. **`dataset_selection_handler.py`** (212 lines) - Dataset selection + runs  
3. **`dataset_validation_handler.py`** (116 lines) - Completeness validation
4. **`dataset_variable_handler.py`** (87 lines) - Variable mapping + formatting
5. **`dataset_export_handler.py`** (275 lines) - Preview + Langfuse export

**Pattern**: Single responsibility handlers with clean delegation

### UI Components (`ui/components/`)
- **`project_selector.py`** - Multi-project navigation with global state
- **`model_settings.py`** - LLM configuration panel
- **`message_editor.py`** - Prompt composition with variables
- **`variables_panel.py`** - Dynamic variable management
- **`dataset_panel.py`** - Batch testing interface

---

## 🧱 Reusable Components (`components/langfuse_k8s/`)

### Langfuse Integration (`langfuse/core.py`)

#### **Bulk Trace Operations** ⚡
- `bulk_fetch_traces_by_run_names()` - Multi-run bulk fetching
- `check_dataset_items_in_traces()` - Local filtering with cached data
- Handles both live trace objects and serialized cached data

#### **Standard Operations**
- `list_prompts()`, `create_prompt()`, `get_prompt_by_version()`
- `list_datasets()`, `create_dataset()`, `get_dataset()`
- `wrap_langfuse_llm_run()` - LLM call tracing with usage tracking

### GCP Integration (`gcp/`)
- **`cloud_storage/core.py`** - GCS file operations with auth fallback
- **`vertexai/`** - Vertex AI integration
- **`logging/`** - Cloud Logging

---

## ⚡ Performance Characteristics

### **Dataset Generator Workflow**
```
Step 3: Validation
- API Calls: 5 bulk fetches (was 5000 individual calls)  
- Caching: Stores trace metadata + outputs
- Speed: Seconds (was minutes)

Step 5: Cross-Join Generation  
- API Calls: 0 (reuses validation cache)
- Processing: Local trace filtering by tags
- Speed: Near-instant for cached workflows
```

### **API Call Optimization**
- **Validation**: 5000 → 5 calls (99.9% reduction)
- **Cross-join**: 5000+ → 0 calls (100% reduction when cached)
- **Total Workflow**: 10,000+ → 0-5 calls

### **Memory & Caching**
- **Trace Cache**: 1-hour expiry with filename-based validation
- **Cache Reuse**: Validation → Cross-join workflow shares data
- **Cleanup**: Auto-removal of expired/corrupted cache files

---

## 🚀 Deployment Configuration

### **Current Cloud Run Setup**
```yaml
resources:
  limits:
    memory: 2Gi  # Sufficient for most datasets after optimization
    cpu: "1"     # Single CPU adequate with bulk fetching
spec:
  timeoutSeconds: 300  # 5 minutes (much faster now)
  containerConcurrency: 2
```

### **For Very Large Datasets (2000+ items)**
```yaml
resources:
  limits:
    memory: 4Gi
    cpu: "2"
spec:
  timeoutSeconds: 900  # 15 minutes
```

### **Security & Multi-User**
- **Authentication**: Google OAuth with session isolation
- **Storage**: User-specific `.nicegui/storage-user-{uuid}.json`
- **Cache Isolation**: Per-user trace cache files
- **Status**: ✅ Verified safe for multi-user deployment

---

## 🛠️ Technical Patterns & Best Practices

### **Service Architecture**
- **Handler Delegation**: Large components split into focused service handlers
- **Single Responsibility**: Each handler manages one specific concern
- **Caching Strategy**: Intelligent caching with automatic cleanup
- **State Management**: Global state for cross-component coordination

### **Performance Patterns**
- **Bulk API Operations**: Always prefer bulk fetches over individual calls
- **Cache-First Architecture**: Check cache before API calls
- **Local Filtering**: Process cached data locally vs. API filtering
- **Filename-Based Validation**: Avoid file I/O for cache expiry checks

### **Error Handling**
- **Graceful Degradation**: Cache misses handled with fallback API calls
- **Automatic Recovery**: Corrupted cache files removed automatically
- **User Feedback**: Progress notifications for long operations

### **Code Quality**
- **Type Safety**: Pyright compliance with proper null checks
- **Domain Knowledge**: Traces always have outputs (no unnecessary None checks)
- **Clean Interfaces**: Thin orchestrators with focused delegates

---

## 🎯 Key User Workflows

### **Dataset Generation** (5-Step Wizard)
1. **Select Prompts** → Choose prompts with version selection
2. **Select Dataset** → Pick target dataset with run filtering  
3. **Validate Completeness** → Bulk check + cache trace data (5 API calls)
4. **Map Variables** → Define output variable names with validation
5. **Generate Dataset** → Cross-join using cached data (0 API calls)

### **Prompt Testing** (Playground)
- Single/batch testing with model parameter configuration
- Dataset integration with consistent run_name timestamps
- Variable management with dynamic detection

### **Cache Management**
- GCS document browsing and processing
- Model selection for cache generation
- Automatic cache maintenance

---

*🤖 Maintained for Claude Code session continuity - Current state reference*