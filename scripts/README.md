# Validação do template

Da raiz, rode `python3 -I scripts/validate-template.py`. O verificador usa apenas a biblioteca padrão do Python 3 e Git. Esse utilitário atende à manutenção do template e pode ser substituído nos projetos derivados. A escolha da linguagem de aplicação continua livre.

A validação confere arquivos obrigatórios, UTF-8, espaços finais, newline, fechamento de blocos de código, links Markdown locais comuns e âncoras de títulos ATX. Também verifica os adaptadores de instruções e aspectos básicos dos formulários e do workflow. No GitHub, o runner faz a leitura do YAML do workflow. Links externos, diagramas, casos avançados de Markdown, semântica e atualidade da documentação dependem de revisão.

No GitHub Actions a validação estrutural roda na integração de PRs e em pushes na `main`. A checagem de evidências confere o formato do título e o preenchimento do modelo da PR. O corpo da PR é lido como dados do evento. O validador executado em PR vem da branch base. Alterações no workflow e no validador exigem revisão humana, inclusive para evitar alterações nas verificações obrigatórias. Parecer técnico, aprovação de código e merge seguem [Contribuição](../CONTRIBUTING.md).
