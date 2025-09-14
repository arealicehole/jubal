# Jubal Module Development Guide

## Creating a New Module

### 1. Basic Structure

```python
# modules/my_module.py
from jubal.core import JubalModule

class MyModule(JubalModule):
    def __init__(self):
        self.name = "my_module"
        self.version = "1.0.0"
    
    def process(self, input_data):
        # Your logic here
        return output_data
    
    def get_schema(self):
        return {
            "input": {"expected": "fields"},
            "output": {"produced": "fields"}
        }
```

### 2. Register with Core

```python
# In your startup/init code
from modules.my_module import MyModule
core.register_module('my_module', MyModule())
```

### 3. Module Types

**Input Modules** (Recall, Voice, File)
- Convert external data → JSON
- Examples: Audio transcription, file parsing

**Processing Modules** (Grok, Analyzer)
- Transform JSON → Enhanced JSON
- Examples: NLP parsing, sentiment analysis

**Output Modules** (Sprint, Calendar, Writer)
- JSON → Action/Display
- Examples: Create schedules, generate reports

### 4. Data Access

Modules can:
```python
# Read from data store
data = self.core.data.get(object_id)

# Write to data store
self.core.data.save(object_id, data)

# Query by type/filters
projects = self.core.data.query(type="project", status="active")

# Emit events
self.core.events.emit("project_updated", project_data)

# Listen for events
self.core.events.on("new_transcript", self.handle_transcript)
```

### 5. Configuration

```yaml
# config/modules/my_module.yml
module:
  name: my_module
  enabled: true
  settings:
    api_key: "your_key"
    timeout: 30
```

### 6. Testing

```python
# tests/test_my_module.py
import pytest
from modules.my_module import MyModule

def test_process():
    module = MyModule()
    result = module.process({"input": "test"})
    assert result["output"] == "expected"
```

## Core Module Examples

- **Recall**: Audio files → Transcript JSON
- **Grok**: Transcript → Structured project data

## Custom Module Ideas

- **Sprint**: Project JSONs → Weekly markdown
- **Calendar**: Project dates → Calendar events  
- **Ideas**: Brain dumps → Organized thoughts
- **Images**: Screenshots → Structured data
- **Files**: Documents → Indexed content