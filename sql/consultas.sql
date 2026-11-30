-- Executar como usuário de leitura do banco do recorte escolhido.
-- O agrupamento preserva as classificações importadas.
SELECT "Tipo", "Estado", sum(ocorrencias) AS registros
FROM report.coortes
GROUP BY "Tipo", "Estado"
ORDER BY "Tipo", "Estado";

SELECT "Categoria", count(*) AS videos, sum("Visualizacoes") AS visualizacoes,
       sum("Curtidas") FILTER (WHERE "Curtidas" IS NOT NULL AND "Visualizacoes" > 0)::numeric
       / nullif(sum("Visualizacoes") FILTER (WHERE "Curtidas" IS NOT NULL AND "Visualizacoes" > 0), 0)
         AS taxa_curtidas
FROM report.fato
WHERE "Tipo" = 'Vídeo público'
GROUP BY "Categoria"
ORDER BY visualizacoes DESC, "Categoria";

SELECT "Data", count(*) AS visualizacoes_registradas
FROM report.fato
WHERE "Tipo" = 'Visualização' AND "Estado" = 'Válido' AND "Data" IS NOT NULL
GROUP BY "Data"
ORDER BY "Data";
