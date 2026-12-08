<!-- Criado em: 07/12/2026 11:09 -->
<!-- Modificado em: 07/12/2026 11:09 -->
# Bug: dependências com vulnerabilidades conhecidas (Dependabot)

- **Origem**: 3 alertas Dependabot abertos em 07/12/2026.
- **Correção**: atualização apenas dos pacotes vulneráveis para a primeira versão corrigida
  (ou mais recente compatível), sem mudar o restante do lockfile/manifesto.

| Pacote | Versão mínima corrigida | Manifesto |
|---|---|---|
| `filelock` | >=4.3.0 | `uv.lock` |

- **Verificação**: lint/testes/build rodados antes e depois da atualização; nenhuma
  regressão introduzida (falhas pré-existentes, se houver, idênticas nos dois casos).
