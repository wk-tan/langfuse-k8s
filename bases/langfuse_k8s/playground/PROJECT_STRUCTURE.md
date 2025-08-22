# Pulsifi AI Studio - Project Structure

## 🎯 Overview
This document outlines the reorganized structure of the playground (Pulsifi AI Studio), designed for better maintainability and clearer separation of concerns.

## 📁 Directory Structure

```
playground/
├── main.py                           # 🚀 Main entry point (was core.py)
├── PROJECT_STRUCTURE.md              # 📋 This documentation
├── config/                           # ⚙️ Configuration management
│   ├── __init__.py
│   └── settings.py                   # Centralized app settings
├── core/                             # 🧠 Core business logic
│   ├── __init__.py
│   ├── auth/                         # 🔐 Authentication
│   │   ├── __init__.py
│   │   └── manager.py                # Auth manager (was auth_manager.py)
│   ├── services/                     # 🛠️ Business services
│   │   ├── __init__.py
│   │   ├── cache_service.py          # Cache management (was cag.py)
│   │   ├── dataset_service.py        # Dataset operations (was dataset2.py)
│   │   ├── prompt_service.py         # Prompt operations (was prompt2.py)
│   │   └── project_service.py        # Project operations (was project2.py)
│   └── utils/                        # 🔧 Shared utilities
│       ├── __init__.py
│       └── common.py                 # Common utility functions
├── ui/                               # 🎨 User interface
│   ├── __init__.py
│   ├── components/                   # 🧩 Reusable UI components
│   │   ├── __init__.py
│   │   ├── dataset_panel.py          # Dataset testing panel
│   │   ├── message_editor.py         # Message editing component
│   │   ├── model_settings.py         # Model configuration panel
│   │   ├── project_selector.py       # Project selection component
│   │   ├── results_panel.py          # Results display component
│   │   └── variables_panel.py        # Variables management panel
│   └── pages/                        # 📄 Page components
│       ├── __init__.py
│       ├── cache_manager.py          # Cache management page (was cache.py)
│       └── playground.py             # Main playground page
└── static/                           # 📁 Static assets (created for future use)
```

## 🔄 Key Changes

### ✅ **File Renames & Moves**
- `core.py` → `main.py` - More descriptive entry point
- `dataset2.py` → `dataset_service.py` - Clear naming convention
- `prompt2.py` → `prompt_service.py` - Clear naming convention  
- `project2.py` → `project_service.py` - Clear naming convention
- `cag.py` → `cache_service.py` - More descriptive name
- `cache.py` → `cache_manager.py` - Avoid confusion with cache_service
- `auth_manager.py` → `manager.py` (in auth folder) - Cleaner structure

### 🏗️ **New Structure Benefits**
1. **Logical Separation**: Business logic vs UI vs Configuration
2. **Clear Naming**: No more numbered files (dataset2, prompt2)
3. **Scalability**: Easy to add new services and components
4. **Maintainability**: Related code is grouped together
5. **Discoverability**: Clear hierarchy makes finding code easier

### 🔧 **Service Layer**
All business logic moved to `core/services/`:
- **CacheService**: Document cache management with GCS
- **DatasetService**: Dataset loading and testing
- **PromptService**: Prompt compilation and execution  
- **ProjectService**: Project and Langfuse client management

### 🎨 **UI Layer**
Clean separation of UI concerns:
- **Components**: Reusable UI building blocks
- **Pages**: Full page implementations
- **No Business Logic**: UI only handles presentation and user interaction

### ⚙️ **Configuration**
Centralized configuration in `config/settings.py`:
- Unified access to all settings
- Import consistency across the application
- Easy environment management

## 🚀 **Usage**

### Starting the Application
```bash
cd /path/to/pulsifi_ai_studio
python main.py
```

### Adding New Features
1. **New Service**: Add to `core/services/`
2. **New UI Component**: Add to `ui/components/`
3. **New Page**: Add to `ui/pages/`
4. **New Config**: Update `config/settings.py`

## 🔗 **Import Patterns**

### Services
```python
from core.services.cache_service import cache_service
from core.services.dataset_service import dataset_service
```

### UI Components
```python
from ui.components.dataset_panel import DatasetPanel
from ui.pages.playground import create_playground_ui
```

### Configuration
```python
from config.settings import app_settings, cache_settings
```

## 📈 **Future Extensibility**

This structure supports easy addition of:
- New authentication providers (`core/auth/`)
- Additional AI services (`core/services/`)
- More UI components (`ui/components/`)
- New pages/features (`ui/pages/`)
- External integrations (`core/services/`)

## 🎯 **Migration Notes**

All imports have been updated to use the new structure. The functionality remains identical, but the codebase is now much more organized and maintainable.

---

*Generated for Pulsifi AI Studio v{VERSION}*