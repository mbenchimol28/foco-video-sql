# Dados e medidas

| Objeto | Granularidade |
|---|---|
| Fato | Uma unidade de informação da fonte, com tipo, estado, ID disponível, data, origem e medidas da unidade |
| Calendario | Um dia por ano abrangido pela fonte, com mês, trimestre e dia da semana ordenado |
| Categorias | Uma linha por categoria, usada como dimensão |
| Qualidade | Uma linha por controle da origem ou da carga |

As dimensões de data e categoria filtram o fato. A tabela de qualidade permanece independente para conservar as contagens da origem.

| Medida | Regra |
|---|---|
| Eventos | `COUNTROWS(Fato)` no contexto de filtros |
| IDs distintos | `DISTINCTCOUNTNOBLANK` para eventos elegíveis |
| Média móvel de 7 dias | Média diária com dias sem eventos incluídos, entre a primeira e a última ocorrência observada |
| Cobertura | Número de registros com atributo observado dividido pelo total elegível |
| Participação da categoria | Volume do contexto sobre o total ao remover apenas a dimensão de categoria |
| Duração | Duração registrada convertida de segundos para minutos |

**Visualização registrada** conta uma ocorrência válida. Ads e registros de outro tipo aparecem nos controles. Inscrições representam o estoque no arquivo. A taxa pública divide as curtidas pelas visualizações apenas nas linhas elegíveis, e os totais públicos são acumulados dos vídeos publicados no recorte.

O fuso para os eventos pessoais é `America/Sao_Paulo`. Os indicadores representam a fonte efetivamente disponível. A consulta DAX de conferência está em `Painel.SemanticModel/DAXQueries` e pode ser confrontada com a saída do R.
