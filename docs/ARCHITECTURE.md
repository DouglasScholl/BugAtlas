# Arquitetura

Descreva a arquitetura efetivamente vigente e registre escolhas propostas em [ADRs](decisions/README.md).

| Tópico | O que registrar |
| --- | --- |
| Visão geral | Fronteiras do sistema, pontos de entrada e arquitetura predominante. |
| Organização | Diretórios, pontos de entrada e convenções de localização. No template, `src/` e `tests/` apenas reservam espaço. |
| Responsabilidades | Módulo, responsabilidade, interfaces públicas e dependências permitidas. |
| Fluxo de dados | Origem, validação, transformação, persistência, destino e falhas. |
| Integrações externas | Contrato, versão, autenticação por referência, timeout e degradação. |
| Dependências | Versões relevantes, finalidade e restrições. |
| Padrões | Regras de comunicação, acoplamento e decisões aceitas relacionadas. |

## Diagrama de exemplo

Substitua pela topologia adotada quando houver fluxos que o diagrama ajude a explicar.

```mermaid
flowchart LR
    Pessoa --> Entrada["Interface"]
    Entrada --> Modulo["Módulo do projeto"]
    Modulo --> Saida["Saída ou integração"]
```
