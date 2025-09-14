# Jubal JSON Standards

## Base Schema

All Jubal objects inherit from:
```json
{
  "id": "unique_identifier",
  "type": "project|idea|task|event|note",
  "created_at": "2025-01-01T00:00:00Z",
  "updated_at": "2025-01-01T00:00:00Z",
  "core": {},
  "custom": {},
  "logs": []
}
```

## Core Fields (Common)

```json
"core": {
  "title": "Human readable name",
  "status": "active|pending|completed|archived",
  "priority": "low|medium|high|urgent",
  "tags": ["tag1", "tag2"],
  "related_ids": ["other_object_ids"]
}
```

## Custom Fields (Module-Specific)

### Project Type
```json
"custom": {
  "client": "Client name",
  "due_date": "2025-01-01",
  "next_step": "What to do next",
  "deliverables": ["list", "of", "items"]
}
```

### Idea Type
```json
"custom": {
  "source": "where it came from",
  "category": "business|tech|creative",
  "confidence": 1-10,
  "resources_needed": ["time", "money", "people"]
}
```

## Event Logs

```json
"logs": [
  {
    "timestamp": "2025-01-01T00:00:00Z",
    "event": "status_change",
    "old_value": "pending",
    "new_value": "active",
    "source": "module_name"
  }
]
```

## Validation Rules

- `id` must be unique across all objects
- `type` determines which modules can process the object
- `core` fields are standardized across modules
- `custom` fields can be anything the module needs
- All timestamps in ISO 8601 format