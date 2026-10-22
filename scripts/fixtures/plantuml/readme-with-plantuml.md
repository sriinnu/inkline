# Design notes

```plantuml
@startuml
[*] --> Draft
Draft --> Review : submit
Review --> Published : approve
Review --> Draft : reject
@enduml
```

```puml
component Api
component Store
Api --> Store
```

```mermaid
graph TD; A-->B
```
