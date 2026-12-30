# Changelog — controle-financeiro-pessoal

Formato baseado em Keep a Changelog. Versões publicadas no GitHub Releases.

## [Unreleased]
### Corrigido
- Data fora do formato exato AAAA-MM-DD (ex.: `20261205`, `2026-W01-1`) é rejeitada ao adicionar/editar/carregar: antes era aceita e o lançamento sumia do resumo e do filtro por mês em silêncio.
- 41 testes.

### Planejado (não lançado)
- Gráfico mensal em texto; meta de economia por categoria

## [1.1.4] - 2026-12-25
- Resumo de changelog do README completo (todas as versões) e social preview atualizado para 39 testes.

## [1.1.3] - 2026-12-24
- `carregar()` rejeita arquivo com ids duplicados, com mensagem amigável de arquivo inválido.
- 39 testes.

## [1.1.2] - 2026-12-22
- Correções da auditoria de 22/12 (validações, segurança de CSV/entrada, acessibilidade onde aplicável), CI ampliado e artes clean padronizadas.
- 38 testes; CI 3.10/3.12 verde.

## [1.1.1] - 2026-12-22
- Correções das rodadas 1 e 2 da auditoria (entradas inválidas, erros honestos).

## [1.1.0] - 2026-12-21
- Atualização grande testada + ZIP para download.

## [1.0.0] - 2026-12-21
- Primeira release pública com ZIP.
