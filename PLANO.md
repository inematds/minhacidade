# Próximas partes

Direção do Nei (01/01/2027): foco no cidadão que quer um lugar com informações; hoje as prefeituras têm tudo misturado. Notícias da comunidade, da Defesa Civil e reclamação. Buscar em sites de reclamações. Sistema para o cidadão mandar mensagem por WhatsApp ou Telegram, cadastrado anônimo, com filtro ético. Capa curta, só os destaques que interessam a todo mundo.

## Feito
- Capa curta, lista de cidades em página própria, destaques nacionais, links de reclamação.
- Filtro por regras, apelido anônimo e segunda validação pelo Claude por assinatura (`recebe/juiz.py`), com testes. Tudo automático, sem fila humana. Não está ligado a canal nenhum.
- Endereço `minhacidade.inema.club`.

## Falta
1. **Telegram** (mais adiante): bot novo (BotFather), serviço recebendo, `processa()` em cada mensagem e publicação só do que sair "aprovada". O que ficar retido não é publicado. Caixa de entrada, apelidos e segredo ficam fora deste repositório, que é público.
2. **WhatsApp** (mais adiante): exige número próprio e a API da Meta; só com autorização.
3. **Reclamações de fora**: o Reclame Aqui bloqueia robô na busca e trata de empresas; o Consumidor.gov.br bloqueia as páginas de reclamação (ver dados abertos deles antes de qualquer coleta). Por ora só os links.
4. **Defesa Civil**: hoje só o INMET. Procurar fonte oficial de alertas por município.
5. **Notícias da comunidade**: dependem do canal do item 1.
