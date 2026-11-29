# Dados e metodologia

| Tabela ou visão | Unidade | Campos analíticos |
|---|---|---|
| `activity` | Uma linha do histórico | ação, data e hora local, UTC, classificação, IDs opcionais de vídeo e canal |
| `video` | Um ID de vídeo conhecido | título, canal, publicação, visibilidade, categoria, duração em milissegundos, autoria |
| `channel` | Um identificador de canal | nome e ID; na ausência de URL reconhecível, a identificação do histórico usa o nome exibido |
| `subscription` | Um canal inscrito | ID do canal |
| `playlist` e `playlist_member` | Uma playlist e uma linha de associação | ID, visibilidade, posição de origem, ID do vídeo |
| `interaction` | Um comentário ou mensagem | tipo, ID do evento, vídeo opcional, data |
| `media` | Um arquivo MP4 | tamanho em bytes |
| `public_video` | Um vídeo da amostra pública | categoria e data de publicação, visualizações, curtidas, comentários e duração em segundos |

- **Visualizações registradas** são eventos de visualização do YouTube na exportação. Registros de Ads são auditados separadamente. Vídeos identificados usam IDs únicos. Horas assistidas exigiriam duração observada de cada sessão.
- **Inscrições** representam os canais presentes no arquivo daquela exportação. Os metadados de publicação têm uma origem diferente do inventário de arquivos MP4.
- **Playlists** são ligadas às suas tabelas de itens por título normalizado e sem ambiguidade. Itens não resolvidos continuam no banco com associação vazia e são contabilizados. Os metadados auxiliares entram na reconciliação por arquivo.
- **Curtidas por 100 visualizações** usa a soma de curtidas dividida pela soma de visualizações somente nas linhas com curtidas conhecidas e visualizações maiores que zero. Ausência de valores é representada por campo vazio. Categorias públicas são os IDs presentes no CSV de origem.
- Séries semanais usam início na segunda-feira. O recorte deriva das datas exportadas e não é extrapolado para todo o histórico. Cada execução é reconstruída da origem e o relatório aponta para um único snapshot.
