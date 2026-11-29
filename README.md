# Foco Vídeo

O Foco Vídeo analisa consumo, inscrições e publicações no YouTube com **SQLite**. O painel usa superfícies grafite, destaques em vermelho e uma grade de indicadores e rankings. O projeto roda com dois conjuntos de dados independentes.

[Dashboard público](https://mbenchimol28.github.io/foco-video-sql/) · [Excel da demonstração](demo/relatorio.xlsx)

## Perguntas e resultados

| Pergunta | Análise |
|---|---|
| Quando usei mais o YouTube? | Eventos por semana, mês e hora local |
| O que concentrou minha atividade? | Vídeos e canais mais frequentes, pesquisas, comentários e chats |
| O que está na minha conta? | Inscrições, publicações, playlists e volume dos arquivos MP4 |
| Como categorias e canais diferem na amostra pública? | Volume de vídeos, totais e taxa de curtidas por visualizações elegíveis |

A demonstração usa **3.951 vídeos de 2.474 canais**. A soma de visualizações é **32,57 bilhões** nos registros da amostra. As contagens são observações acumuladas dos vídeos selecionados pela autora. A série por ano representa datas de publicação dos vídeos da amostra. [YouTube Video Metadata, v1](https://data.mendeley.com/datasets/4gf2nhbr9d/1)

## Fluxo

```mermaid
flowchart LR
  E["Takeout local ou CSV público"] --> P["Validação e carga Python"]
  P --> S["SQLite: tabelas, índices e views"]
  S --> R["Snapshot report.json"]
  R --> D["Dashboard responsivo"]
  R --> X["Excel"]
```

O modo pessoal classifica a origem do evento pelo identificador do produto ou host. Google Ads e registros que não representam visualizações ou pesquisas entram na auditoria. O banco armazena um registro por ocorrência, preservando o segundo evento mesmo quando duas ocorrências são idênticas. O modelo e as views estão em `sql/schema.sql` e `sql/demo.sql`.

## Rodar no Windows

Use Python 3.12+ e execute na raiz do repositório.

```powershell
python -m pip install -r requirements.txt

$origem = 'D:\caminho\Takeout\YouTube e YouTube Music'
python -m analytics build --mode takeout --source $origem --out ../foco-video-privado
python -m analytics serve --out ../foco-video-privado
```

Em outro terminal, abra `http://127.0.0.1:8765/`. Para reproduzir a demonstração, use o CSV aprovado.

```powershell
$fonte = Get-Content data/source.json -Raw | ConvertFrom-Json
Invoke-WebRequest -Uri $fonte.download -OutFile ../youtube-video-metadata-v1.csv
python -m analytics build --mode demo --source ../youtube-video-metadata-v1.csv --out ../foco-video-demo
python -m analytics serve --out ../foco-video-demo --port 8767
```

## Planilha e painel

O comando `build` grava um snapshot completo e retorna o caminho. `current` devolve esse caminho depois. `serve` disponibiliza o painel no endereço local mostrado no terminal. A planilha da demonstração também pode ser baixada [diretamente](demo/relatorio.xlsx).

O gerador opcional `tools/workbook.mjs` lê o `report.json` do snapshot e cria `relatorio.xlsx` no mesmo diretório. Use Node.js com o runtime `@oai/artifact-tool` do Codex. No Windows, copie o gerador para um diretório de trabalho externo ao Git e crie ali uma junção `node_modules` para a pasta de módulos indicada por **Workspace Dependencies**.

```powershell
node <diretorio-do-gerador>/workbook.mjs <pasta-do-snapshot>
```

O painel e o Excel usam os mesmos indicadores. O Excel tem resumo, gráfico com dados vinculados à planilha, séries, tabelas e auditoria. A busca do painel filtra a tabela selecionada. Os cartões resumem a importação completa. Horários pessoais são exibidos em `America/Sao_Paulo`.

## Testes e publicação

```powershell
python -m unittest discover -s tests -v
python tools/stage_demo.py ../site-demo-verificado
```

O GitHub Actions verifica a origem e os hashes, empacota o site e faz o deploy. Ao atualizar a fonte, revise a licença, versione o manifesto, reproduza o relatório público e a planilha e só então atualize `demo/sha256.json`. Ative **GitHub Actions** como origem em **Settings > Pages** ao criar um fork publicável.

O código usa a licença [MIT](LICENSE). Os dados públicos derivados seguem a atribuição em [DATA_LICENSE.md](DATA_LICENSE.md). Veja também [Dicionário de dados e metodologia](docs/dados.md) e [Segurança](SECURITY.md).
