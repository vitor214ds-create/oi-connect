# Métricas e horários

Em Relatórios, selecione uma publicação confirmada pela API e use **Consultar métricas**. A conta deve permanecer conectada e ter acesso aos dados. A operação consulta o provedor e pode consumir cota. Não há varredura automática. Leituras não vazias ficam no SQLite privado, inclusive zeros informados. Consultas vazias e falhas não apagam leituras anteriores. O botão **Histórico** mostra até 100 leituras por página. O CSV da tela inclui a última medição disponível por publicação.

## Comparação

Filtre por conta, rede ou marca e informe as duas datas. O quadro operacional considera a data programada. A audiência usa a data de confirmação registrada no estúdio e o fuso selecionado. Compara a seleção com o intervalo imediatamente anterior de igual número de dias, por vídeo original e hora local, mantendo contas e métricas separadas. As exportações do mesmo vídeo compartilham o grupo do original. Cada média usa uma leitura acumulada por publicação com a métrica disponível. A diferença é a média atual menos a anterior. Um traço indica ausência de amostra. Não representa variação de seguidores nem interações ocorridas somente no período. Conteúdos mais antigos podem ter acumulado mais exposição.

## Programação

Na criação do lote escolha **Desempenho histórico por conta** e mantenha vários horários possíveis. O estúdio classifica horários livres pela mediana das últimas medições das publicações confirmadas nos últimos 180 dias. Usa visualizações no YouTube, curtidas no Facebook e Instagram e impressões no Pinterest. Compara somente a própria conta. São necessárias três publicações distintas por faixa de uma hora e duas faixas elegíveis com medianas diferentes. Empates usam ordem cronológica. Horários sem amostra suficiente vêm depois dos classificados. O estúdio mantém a ordem dos vídeos nas vagas escolhidas. Destinos assistidos ou sem histórico suficiente usam distribuição equilibrada, com aviso na prévia. A confirmação revalida as vagas. É uma heurística, sem previsão garantida de desempenho.

## Verificação

Execute `python -m unittest test_insights test_schedule test_social`. As medições dos testes são simuladas, com banco isolado. A operação em contas reais depende de permissões externas.
