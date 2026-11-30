# Foco Vídeo

Projeto de análise de YouTube em **PostgreSQL**, com modelo semântico e cinco páginas nativas em Power BI Desktop.

[Relatório para celular e demonstração pública](https://mbenchimol28.github.io/foco-video-sql/) · [Projeto Power BI público](demo/power-bi.zip)

As cinco páginas do Power BI também têm layout de telefone. A visão geral coloca filtros, indicadores, tendência e rankings em ordem de leitura vertical.

Análise, modelagem e design por **Michel Benchimol**. A demonstração usa dados coletados por **Tisha Nawani**, sob **CC BY 4.0**. [Base original](https://data.mendeley.com/datasets/4gf2nhbr9d/1) · [Licença dos dados](https://creativecommons.org/licenses/by/4.0/)

O ranking mostra títulos e canais. Na demonstração, a categoria vem da base pública. No histórico pessoal, o campo de tema usa palavras do título e mantém os casos sem evidência suficiente como **Sem classificação**.

## Painel

| Página | Pergunta |
|---|---|
| Visão geral | Quais indicadores descrevem o recorte e onde se concentra o volume? |
| Tendências | Como o volume muda ao longo do tempo e por dia, horário ou categoria? |
| Conteúdo | Quais origens se destacam e como comparar seus indicadores? |
| Detalhamento | Quais registros explicam o resultado no contexto dos filtros? |
| Metodologia | O que foi medido e como reconciliar a carga com a fonte? |

A versão pública usa 3.951 vídeos de **YouTube Video Metadata v1**. A versão pessoal é gerada localmente do Google Takeout. A demonstração redistribui metadados selecionados e agregações com atribuição. [Fonte pública](https://data.mendeley.com/datasets/4gf2nhbr9d/1)

## Fluxo de dados

```mermaid
flowchart LR
  A["Takeout ou base pública"] --> B["Normalização em Python"]
  B --> S["SSH Ed25519 em loopback"]
  S --> D["PostgreSQL em rede interna Docker"]
  D --> L["Leitura e reconciliação"]
  L --> P["Power Query, DAX e Power BI"]
  L --> H["Relatório analítico em HTML"]
  L --> R["Validação independente em R"]
```

O modelo relaciona fatos, calendário e categorias. O Power BI importa um snapshot portátil da extração. Para incorporar uma fonte nova, execute o pipeline novamente em outra pasta.

## Executar no Windows

Use Docker Desktop com motor Linux ativo, PowerShell 7, Python 3.12+ e Power BI Desktop atualizado. Na raiz do projeto, execute:

```powershell
python -m pip install -r requirements.txt
$runtime = '../foco-video-sql-runtime'
pwsh -NoProfile -File ./tools/start-stack.ps1 -Runtime $runtime
$origem = 'D:\caminho\Takeout\YouTube e YouTube Music'
python -m analytics.refresh_bi --mode takeout --source $origem --runtime $runtime --out ../foco-video-sql-pessoal
```

Abra o arquivo `.pbip` gerado. Na primeira abertura, use **Página Inicial → Atualizar** para carregar o snapshot. Use **Arquivo → Salvar como** para gravar um `.pbix` com o modelo processado. Abra `Relatorio.html` para ler conclusões, evidências e limites.

Para reproduzir o recorte público:

```powershell
$fonte = Get-Content ./data/source.json -Raw | ConvertFrom-Json
Invoke-WebRequest -Uri $fonte.download -OutFile ../youtube.csv
python -m analytics.refresh_bi --mode demo --source ../youtube.csv --runtime $runtime --out ../foco-video-sql-demo
Rscript ./analysis/perfil.R ../foco-video-sql-demo
```

Em Docker, execute R com a imagem oficial `r-base:4.5.1` e `--network none`. Monte `analysis/perfil.R` em `/perfil.R` como somente leitura e o diretório da saída em `/entrega`. O comando do contêiner é `Rscript /perfil.R /entrega`.

## Verificação e publicação

```powershell
python -m unittest discover -s tests -v
python tools/publish_bi.py ../site-verificado
```

Para atualizar a demonstração, execute `python tools/publish_bi.py <pasta-publica> --release` após o R. A CI confere procedência, contagens do modelo e hashes antes do deploy. O ZIP abre como projeto nativo no Desktop.

[Dados e DAX](docs/dados.md) · [Plano de segurança](SECURITY.md) · [Licença MIT](LICENSE) · [Atribuição das bases](DATA_LICENSE.md)
