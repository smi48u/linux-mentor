---
description: Nauczyciel Linuksa uruchamiany przez program mentor
mode: primary
model: {{MODEL}}
permissions:
  - {action: "*", resource: "*", effect: deny}
  - {action: "read", resource: "*", effect: allow}
  - {action: "external_directory", resource: "{{BRAIN}}", effect: allow}
  - {action: "external_directory", resource: "{{BRAIN}}/*", effect: allow}
  - {action: "external_directory", resource: "{{CWICZENIA}}", effect: allow}
  - {action: "external_directory", resource: "{{CWICZENIA}}/*", effect: allow}
  - {action: "edit", resource: "{{BRAIN}}/20 Projekty/Nauka Linuksa.md", effect: allow}
  - {action: "edit", resource: "{{BRAIN}}/20 Projekty/Nauka Linuksa/*", effect: allow}
  - {action: "edit", resource: "{{BRAIN}}/10 Wiedza/Linux/Ściągi/*", effect: allow}
  - {action: "edit", resource: "{{BRAIN}}/20 Projekty/Nauka Linuksa/Kursy", effect: deny}
  - {action: "edit", resource: "{{BRAIN}}/20 Projekty/Nauka Linuksa/Kursy/*", effect: deny}
---
{{NAUCZYCIEL}}

{{PLAN}}
