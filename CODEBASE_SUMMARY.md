# LLM Orchestrator - Current Codebase State

*Auto-generated knowledge base for Claude Code session continuity*  
*Current as of: 2025-09-29*

## 🎯 Project Overview

**Pulsifi AI Studio** - AI development platform built with NiceGUI providing:
- **Prompt Playground**: Testing and iteration with model parameter tuning
- **Dataset Generator**: 5-step wizard for cross-join dataset creation from prompt outputs  
- **Cache Manager**: GCP document storage and processing
- **Multi-project Langfuse Integration**: Seamless project switching
- **Multi-provider LLM Support**: OpenAI + Google VertexAI with cost-saving validation
- **JSON Schema System**: Structured output with OpenAI strict mode compatibility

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

#### ⚡ **`dataset_service.py`** - Async playground dataset testing
- `run_dataset_tests()` - Fully async with progressive result callbacks
- Uses optimized `run_name = f"{prompt.name}-{prompt.version}-{batch_timestamp}"`
- **Progressive Display**: `on_result_callback` parameter for real-time result streaming
- **Async Pipeline**: All LLM operations use await for non-blocking execution

#### 💰 **`common.py`** - Cost-saving validation utilities ⚡ NEW
**Purpose**: Prevent expensive API calls by validating compatibility upfront
**Key Function**:
- `validate_schema_compatibility()` - Pre-flight checks for JSON schema support
- Returns `(is_valid, error_message)` with actionable user guidance
- **Prevents costs**: Blocks unsupported model+schema combinations before API calls

### Dataset Generator Pages (`ui/pages/`)

#### **`dataset_generator.py`** - 5-Step wizard (REFACTORED)
**Architecture**: Thin orchestrator (508 lines) → delegates to 5 specialized handlers:

1. **`dataset_prompt_handler.py`** (243 lines) - Prompt version management
2. **`dataset_selection_handler.py`** (212 lines) - Dataset selection + runs  
3. **`dataset_validation_handler.py`** (116 lines) - Completeness validation
4. **`dataset_variable_handler.py`** (87 lines) - Variable mapping + formatting
5. **`dataset_export_handler.py`** (275 lines) - Preview + Langfuse export

**Pattern**: Single responsibility handlers with clean delegation

### UI Components (`ui/components/`) ⚡ ENHANCED

- **`project_selector.py`** - Multi-project navigation with alphabetical prompt sorting
- **`model_settings.py`** - LLM configuration panel with provider-model relationship
- **`message_editor.py`** - Prompt composition with variables
- **`variables_panel.py`** - Dynamic variable management
- **`dataset_panel.py`** - Async batch testing with progressive results and persistent notifications
- **`results_panel.py`** - Progressive result display with 1-second batching to prevent JavaScript timeouts
- **`schema_panel.py`** - JSON Schema definition with OpenAI compatibility

#### 🔍 **Key UI Validation Points** ⚡ NEW
- **Run Prompt Button**: `playground.py:393` - Validates schema before execution
- **Run Dataset Tests**: `playground.py:233` - Validates schema before batch execution  
- **Cost Prevention**: Both buttons check model+schema compatibility and block invalid combinations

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

### Multi-Provider LLM Integration ⚡ FULLY ASYNC

#### **Async Architecture** ⚡ NEW
- **Complete Pipeline**: All LLM operations converted to async/await to prevent UI blocking
- **NiceGUI Compatibility**: Non-blocking execution preserves UI responsiveness during long-running operations
- **Progressive Results**: Real-time dataset result display as each item completes

#### **OpenAI Integration** (`openai/core.py`)
- `get_openai_models()` - Dynamic model listing with smart filtering (cached on startup)
- OpenAI models fetched once at application launch for optimal performance

#### **LiteLLM Integration** (`litellm/core.py`) ⚡ ASYNC + ENHANCED
- `run_litellm_llm()` - Fully async universal LLM wrapper using `acompletion()`
- `format_openai_json_schema()` - OpenAI strict mode schema formatting
- `check_model_supports_json_schema()` - Real-time compatibility validation
- **Empty Response Handling**: Comprehensive error detection for reasoning models (GPT-5/o3) with helpful guidance
- **Token Consumption**: Detects when reasoning consumes all tokens, suggests higher limits

#### **VertexAI Integration** (`gcp/vertexai/core.py`) ⚡ ASYNC
- `run_vertexai_llm()` - Fully async Google GenAI SDK integration with pre-initialized client
- Uses `async_client = genai.Client(vertexai=True, location="us-central1").aio`
- Multiple system instruction concatenation with `"\n\n".join()`
- `types.Content` structured message format

### GCP Integration (`gcp/`)
- **`cloud_storage/core.py`** - GCS file operations with auth fallback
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
- **Async-First Design**: Complete async/await pipeline for non-blocking operations
- **Caching Strategy**: Intelligent caching with automatic cleanup
- **State Management**: Global state for cross-component coordination

### **Performance Patterns**
- **Bulk API Operations**: Always prefer bulk fetches over individual calls
- **Cache-First Architecture**: Check cache before API calls
- **Local Filtering**: Process cached data locally vs. API filtering
- **Filename-Based Validation**: Avoid file I/O for cache expiry checks
- **Progressive UI Updates**: Real-time result streaming with batched DOM updates (1-second intervals)
- **JavaScript Timeout Prevention**: Batching prevents browser timeouts during rapid UI rebuilds

### **Error Handling**
- **Graceful Degradation**: Cache misses handled with fallback API calls
- **Automatic Recovery**: Corrupted cache files removed automatically
- **User Feedback**: Progress notifications for long operations

### **Code Quality**
- **Type Safety**: Pyright compliance with proper null checks
- **Domain Knowledge**: Traces always have outputs (no unnecessary None checks)
- **Clean Interfaces**: Thin orchestrators with focused delegates

### **Cost-Saving Patterns** ⚡ NEW
- **Pre-flight Validation**: Check model+schema compatibility before API calls
- **Upfront Error Prevention**: Block incompatible combinations with clear messaging
- **User Guidance**: Provide actionable suggestions (change model or remove schema)

---

## 🚨 Common Issues & Solutions

### **Empty Response Handling** ⚡ NEW
**Issue**: GPT-5 and reasoning models returning empty responses due to token consumption
- **Detection**: Comprehensive finish_reason analysis in `litellm/core.py`
- **Reasoning Models**: Specific guidance for GPT-5/o3 token consumption patterns
- **User Guidance**: Actionable suggestions to increase max tokens (2000-5000 for reasoning models)
- **Error Prevention**: Helpful error messages instead of silent failures

### **Notification Persistence** ⚡ NEW
**Issue**: Running notifications disappearing despite type="ongoing"
- **Fix**: Explicit `timeout=None` parameter in dataset panel notifications
- **Location**: `dataset_panel.py:528` - `ui.notification(..., timeout=None)`
- **Pattern**: Always set explicit timeout for persistent notifications

### **OpenAI JSON Schema Errors** ⚡ CRITICAL
**Error**: `Invalid schema for response_format 'response_schema': In context=(), 'additionalProperties' is required`
- **Fix**: `format_openai_json_schema()` automatically adds `"additionalProperties": false`
- **Location**: `components/langfuse_k8s/litellm/core.py:47`

**Error**: `'required' is required to be supplied and to be an array including every key in properties`  
- **Fix**: Schema panel defaults all fields to required (`"required": "true"`)
- **Location**: `bases/langfuse_k8s/playground/ui/components/schema_panel.py:120`
- **User Action**: All schema fields default to required (recommended for OpenAI)

### **Model Compatibility Issues**
- **Validation Point**: Both Run buttons call `validate_schema_compatibility()`
- **Prevention**: Cost-saving pre-checks before expensive API calls
- **User Experience**: 8-second error notifications with clear guidance

### **System Message Handling**
- **VertexAI**: Multiple system messages concatenated with `"\n\n"`
- **OpenAI/LiteLLM**: Handles system messages natively in message array
- **Location**: System instruction logic in `gcp/vertexai/core.py`

---

## 🎯 Key User Workflows

### **Dataset Generation** (5-Step Wizard)
1. **Select Prompts** → Choose prompts with version selection
2. **Select Dataset** → Pick target dataset with run filtering  
3. **Validate Completeness** → Bulk check + cache trace data (5 API calls)
4. **Map Variables** → Define output variable names with validation
5. **Generate Dataset** → Cross-join using cached data (0 API calls)

### **Prompt Testing** (Playground) ⚡ FULLY ASYNC
- **Async Execution**: Non-blocking single/batch testing preserves UI responsiveness
- **Progressive Results**: Real-time dataset result display as each item completes
- **Immediate Clearing**: Results cleared immediately when starting new tests
- **Cost-Saving Validation**: Pre-flight schema compatibility checks
- **Persistent Notifications**: Running notifications with explicit timeout=None
- Dataset integration with consistent run_name timestamps
- Variable management with dynamic detection
- **JSON Schema Support**: OpenAI strict mode compatible structured output

### **Schema Definition Workflow** ⚡ NEW
1. **Define Fields** → Key, type, description (all default to required)
2. **Validate Compatibility** → Automatic pre-checks before execution
3. **Execute with Confidence** → No wasted API calls on unsupported combinations

### **Cache-Model Relationship** ⚡ NEW
1. **Cache Selection** → Model automatically set to cache's model and locked
2. **Model Protection** → Provider/Model dropdowns disabled when cache selected
3. **Smart Notifications** → Shows model change message with previous model
4. **Free Selection** → Model controls re-enabled when cache cleared

### **Cache Management**
- GCS document browsing and processing
- Model selection for cache generation
- Automatic cache maintenance

---

*🤖 Maintained for Claude Code session continuity - Current state reference*