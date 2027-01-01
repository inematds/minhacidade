# Falhas

| data | o que quebrou | menor correção | prompt \| infra |
|---|---|---|---|
| 01/01/2027 | 1ª rodada automática barrada: a conferência tomou "OPERAÇÃO" (Ã maiúsculo certo) por acento quebrado | só acusar "Ã" seguido de símbolo; caso no teste | prompt |
| 01/01/2027 | Curitiba e Campos do Jordão com a data do cabeçalho do site (sempre hoje) no lugar da data da notícia | data de hoje sem hora não vale; casos no teste | prompt |
| 01/01/2027 | Páginas de secretaria de Barreirinhas entraram como notícia do dia | `gerar.py` descarta endereço com `/secretarias/` | infra |
