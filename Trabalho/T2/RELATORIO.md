# Relatório SimES: simulador de E/S e de sistema de arquivos

**Integrantes:** Eduardo Matte Zanardo dos Santos, Henrique Ramos Mayer

**Repositório:** https://github.com/HenriqueMayer/PUCRS-operating-systems/tree/main/Trabalho/T2

## 0. Resumo

Implementamos o núcleo do SimES e o módulo M3 (DMA e buffering). Os 26 testes automáticos rodam sem falhas, com 8 pulados por pertencerem a partes fora do escopo, e os experimentos X1 a X5 e X8 terminam com status `ok`. Os três resultados principais são:

1. No X1, o SSTF teve o menor tempo de resposta médio nas quatro cargas (de 10.241 ms para 17 ms na sequencial). O SCAN foi pior que o FCFS na carga concentrada, porque vai até a borda do disco a cada inversão.
2. No X2, o polling ocupou 86% da CPU no disco rígido, contra 1,1% da interrupção. No dispositivo rápido a relação se inverteu (0,53% contra 1,12%).
3. No X8, o custo de CPU do DMA ficou constante em 0,045%, e o da interrupção chegou a 10,8% com 256 blocos. O segundo buffer reduziu o tempo total em até 50%, e o terceiro não trouxe ganho.

## 1. Escopo realizado

| Parte | Situação | Observação |
|------------------|-----|-----------------|
| N1 · Dispositivo (fornecido) | usado | Sem alteração. |
| N2 · Subsistema de E/S (SSTF, SCAN, polling, interrupção) | completo | Os 5 testes de escalonadores e de CPU passam. |
| N3 · Sistema de arquivos | completo | Os 8 testes do sistema de arquivos passam. |
| N4 · Experimentos X1 a X5 e relatório | completo | X1 a X5 com status `ok` em `resultados/experimentos.csv`. |
| M3 · DMA e buffering | completo | Os 2 testes do módulo passam; X8 com status `ok`. |
| Integração (grupos de 4) | não se aplica | Grupo de 2 integrantes. |
| Bônus flash | não feito | Fora do escopo. |

Resultado dos testes automáticos (`python3 executar.py testes`): `Ran 26 tests in 0.003s`, `OK (skipped=8)`. Os 8 testes pulados são dos módulos M1, M2, M4, M5 e M6 e da integração.

## 2. Implementação

### N2: Subsistema de E/S

**Onde:** `simes/es/escalonadores.py` (classes `SSTF` e `SCAN`) e `simes/es/cpu.py` (função `custo_cpu`).

**Decisões:** O SSTF escolhe a requisição com a menor distância até a cabeça; em caso de empate, vence a que chegou antes, como exige a regra do arquivo. O SCAN atende a requisição mais próxima na direção atual, e uma requisição no cilindro da cabeça conta como à frente nas duas direções. Sem requisição à frente, o braço vai até a borda do disco, inverte a direção e atende a requisição mais próxima da borda; esse percurso é informado ao simulador, que soma o deslocamento e o tempo de busca. O polling custa a duração do atendimento, e a interrupção custa uma interrupção e uma cópia por bloco. As constantes vêm de `parametros.py`.

**Dificuldades:** Não registramos dificuldades relevantes nesta parte. O que exige mais atenção são as regras de desempate e de direção, conferidas pelos testes com a fila de exemplo do livro (236 cilindros no SSTF, 236 no SCAN descendo e 331 no SCAN subindo).

### N3: Sistema de arquivos

**Onde:** `simes/arquivos/sistema.py`, nos métodos `resolver`, `mkdir`, `create`, `open`, `read`, `write`, `seek`, `close` e `unlink` e no auxiliar `_resolver_pai`.

**Decisões:**

- **Caminhos.** `_resolver_pai` percorre o caminho a partir da raiz e lê o bloco de cada diretório até o pai do último componente (1 leitura por diretório). `resolver`, `mkdir`, `create` e `unlink` usam esse mesmo percurso, e assim todas pagam o custo de leitura previsto nas regras.
- **Tabelas.** `open` cria uma entrada na tabela do processo, com posição e modo, e cria ou reutiliza a entrada global do arquivo, cujo contador soma as aberturas de todos os processos. `close` desfaz as duas coisas e remove a entrada global quando o contador chega a zero.
- **Leitura e escrita.** `read` lê só os blocos que contêm os bytes pedidos, até o fim do arquivo. `write` estende o arquivo quando necessário, grava os blocos e marca os metadados como alterados; o `close` seguinte grava o bloco do diretório pai.
- **Remoção de arquivo aberto.** `unlink` remove o nome do diretório. Se o arquivo ainda está aberto, os blocos só são liberados no `close` que zera o contador.
- **Erros.** Cada operação devolve o código de erro adequado, como `ENOENT`, `EEXIST`, `EISDIR` e `EBADF`. Se a alocação falha por falta de espaço, o FCB criado é descartado.

**Dificuldades:** Não registramos dificuldades relevantes nesta parte. O ponto mais delicado é seguir as regras de custo em todas as operações, porque os testes contam as leituras e as escritas de cada uma. Por isso concentramos a leitura dos diretórios numa única função.

### M3: DMA e buffering

**Onde:** `simes/es/cpu.py` (ramo `dma` de `custo_cpu`) e `simes/es/buffering.py` (função `simular_buffering`).

**Decisões:** O DMA custa um valor fixo por requisição, a programação da controladora mais uma interrupção, qualquer que seja o número de blocos. O buffering é calculado bloco a bloco, com dois instantes para cada bloco: quando o produtor termina de gerar o bloco e quando o dispositivo termina de gravar esse bloco. O produtor só começa um bloco quando terminou o anterior e há um buffer livre. O dispositivo só começa a gravar um bloco quando ele está pronto e a gravação anterior terminou. O tempo que o produtor passa esperando um buffer é somado como bloqueio. Como os blocos são tratados em ordem, esse cálculo dispensa uma fila de eventos.

**Dificuldades:** Não registramos dificuldades relevantes nesta parte. O ponto de atenção é que o buffer só fica livre quando a gravação termina, não quando começa; o teste confere esse caso.

## 3. Experimentos

### X1 — Escalonadores sob quatro padrões de carga

**Hipótese:** O FCFS deve ter o maior deslocamento do braço e o maior tempo de resposta médio nas quatro cargas. O SSTF deve ter o menor deslocamento, e o SCAN deve ficar perto dele, um pouco acima por ir até a borda do disco antes de inverter. A diferença para o FCFS deve ser maior nas cargas sequencial e em rajadas. Na sequencial, o FCFS alterna entre duas regiões distantes: cada atendimento deve custar cerca de 16 ms, contra 6 ms entre chegadas, e a fila deve crescer o tempo todo. Nas rajadas, a fila chega a 50 requisições, mas o tempo de resposta deve cair menos que o deslocamento, porque a latência rotacional de 4,17 ms não depende do escalonador. A diferença deve ser menor na carga concentrada, em que o braço se move pouco e a fila é curta. A maior espera do SSTF deve superar a do SCAN, sobretudo na concentrada, porque o SSTF adia as requisições distantes da região mais acessada.

**Fundamentação:** O FCFS atende na ordem de chegada e ignora a posição do braço; no exemplo do livro ele percorre 640 cilindros, contra 236 do SSTF (Silberschatz, 10.4.1 e 10.4.2). O SSTF escolhe sempre a requisição mais próxima e pode deixar as distantes esperando sem limite, o que o livro chama de inanição (10.4.2). O SCAN varre o disco de uma borda à outra, o que limita essa espera (10.4.3). Com uma única requisição pendente, todos os algoritmos se comportam como o FCFS (10.4.6). No modelo, o tempo de um atendimento é a soma da busca (1,0 ms mais 0,003 ms por cilindro), da latência rotacional (4,17 ms, ou zero se o bloco é o seguinte ao último transferido) e da transferência (0,04 ms por bloco). O escalonador só altera a busca.

**Configuração:** Disco rígido do modelo (5.000 cilindros, braço começando no cilindro 0), conclusão por interrupção e 12 execuções: 3 escalonadores (FCFS, SSTF e SCAN) em 4 cargas de 2.000 requisições de 8 blocos.

- `cargas/es_sequencial.txt`: dois processos alternados, cada um lendo ou gravando em sequência numa região distante da outra; uma chegada a cada 6 ms, em média.
- `cargas/es_aleatoria.txt`: blocos sorteados em todo o disco; uma chegada a cada 12 ms.
- `cargas/es_concentrada.txt`: 80% das requisições nos cilindros 0 a 999; uma chegada a cada 12 ms.
- `cargas/es_rajadas.txt`: 40 rajadas de 50 requisições simultâneas, uma rajada a cada 600 ms.

Medimos o deslocamento do braço (cilindros), o tempo de resposta médio e no percentil 95, a maior espera na fila (ms) e a vazão (requisições por segundo).

**Resultados:** A tabela traz as 12 execuções. O gráfico mostra o tempo de resposta médio em escala logarítmica.

| Carga | Escalonador | Deslocamento (cilindros) | Resposta média (ms) | Resposta p95 (ms) | Maior espera (ms) | Vazão (req/s) |
|---|---|---:|---:|---:|---:|---:|
| sequencial | FCFS | 7.184.093 | 10.241,05 | 19.565,45 | 20.598,06 | 61,48 |
| sequencial | SSTF | 2.336.365 | 17,39 | 32,79 | 37,44 | 167,49 |
| sequencial | SCAN | 2.469.069 | 23,21 | 43,65 | 48,59 | 167,41 |
| aleatória | FCFS | 3.316.472 | 50,10 | 145,09 | 193,52 | 82,45 |
| aleatória | SSTF | 2.631.714 | 20,99 | 48,61 | 116,65 | 82,45 |
| aleatória | SCAN | 3.372.680 | 31,53 | 65,06 | 116,73 | 82,36 |
| concentrada | FCFS | 1.864.164 | 19,80 | 48,57 | 96,02 | 83,81 |
| concentrada | SSTF | 1.613.030 | 15,02 | 37,20 | 130,52 | 83,81 |
| concentrada | SCAN | 3.338.708 | 33,20 | 68,33 | 118,75 | 83,70 |
| em rajadas | FCFS | 3.341.490 | 266,97 | 505,32 | 597,29 | 83,46 |
| em rajadas | SSTF | 209.811 | 147,49 | 277,72 | 296,99 | 84,42 |
| em rajadas | SCAN | 199.955 | 148,62 | 278,70 | 285,44 | 84,43 |

![X1: tempo de resposta médio por carga e escalonador, em escala logarítmica](graficos/relatorio_X1_resposta_media.png)

**Evidências:** `resultados/es.csv` (linhas com `experimento=X1`); `graficos/X1_resposta_media_ms.png`; `graficos/X1_deslocamento_total.png`; `graficos/X1_espera_max_ms.png`; `graficos/relatorio_X1_resposta_media.png`.

**Análise:** O SSTF teve o menor tempo de resposta nas quatro cargas e o menor deslocamento em três; nas rajadas, o SCAN percorreu 4,7% menos. As maiores diferenças para o FCFS apareceram onde esperávamos.

Na carga sequencial, cada atendimento do FCFS custou 16,27 ms, o valor do modelo para cruzar os 3.592 cilindros entre as duas regiões (11,78 ms de busca, 4,17 ms de rotação e 0,32 ms de transferência). Como chega uma requisição a cada 6 ms, a fila cresceu sem parar, e a maior espera foi de 20,6 s. O SSTF e o SCAN atendem primeiro as requisições da região em que o braço está, que custam só a transferência, e a vazão igualou a taxa de chegada (167 requisições por segundo).

Nas rajadas, o SCAN percorreu 4.999 cilindros por rajada, uma varredura do disco, contra 83.537 do FCFS. O deslocamento caiu 94%, mas o tempo de resposta caiu 45%: cada atendimento paga pelo menos 5,49 ms de busca mínima, rotação e transferência, que nenhum escalonador elimina.

Na carga aleatória, o SSTF reduziu o deslocamento em só 20,6%, porque a fila é curta: pela fórmula de Little (n = λ × W; Silberschatz, 6.8.2), há em média 1,7 requisição no sistema. Mesmo assim o tempo de resposta caiu 58,1%. No FCFS o disco fica ocupado 86,3% do tempo (ver X2), e perto da saturação um ganho pequeno no atendimento esvazia a fila.

Dois resultados contrariaram a hipótese. Primeiro, o SCAN não ficou perto do SSTF nas cargas aleatória e concentrada, e na concentrada foi pior que o FCFS (33,20 ms contra 19,80 ms). O nosso SCAN segue a definição: sem requisição à frente, o braço vai até a borda antes de inverter. Com 80% das requisições nos cilindros 0 a 999, cada inversão pode custar uma ida ao cilindro 4.999 e a volta, cerca de 26 ms de busca. O LOOK, que inverte na última requisição (10.4.5), evitaria esse percurso, mas pertence ao módulo M2, fora do nosso escopo. Segundo, a maior espera do SSTF só superou a do SCAN na carga concentrada (130,52 ms contra 118,75 ms) e nas rajadas (296,99 ms contra 285,44 ms). Na concentrada, o SSTF teve a menor média e a maior espera das três políticas, que é a inanição descrita no livro. Na aleatória as esperas empataram, e na sequencial a do SSTF foi menor, porque com só duas regiões ele esvazia uma e é obrigado a ir para a outra.

**Veredito:** PARCIALMENTE CONFIRMADA

### X2 — Polling × interrupção conforme o dispositivo

**Hipótese:** No disco rígido, o polling deve gastar muito mais CPU que a interrupção: acima de 80% do tempo, contra cerca de 1%. A CPU fica em espera ocupada durante a busca e a rotação, que duram milissegundos, enquanto as 8 interrupções e cópias de uma requisição somam 0,136 ms. No dispositivo rápido, a relação deve se inverter: atender 8 blocos leva 0,064 ms, e o polling deve gastar cerca de metade da CPU que a interrupção gasta. No disco rígido, a carga sequencial deve aumentar o custo do polling, porque o disco fica ocupado quase o tempo todo.

**Fundamentação:** Consultar o dispositivo custa poucas instruções, mas o polling desperdiça CPU quando o dispositivo demora a ficar pronto (Silberschatz, 13.2.1). A interrupção libera a CPU durante a espera, e em troca cada interrupção custa salvar o estado, executar o tratador e restaurar o estado (13.2.2). Por isso o livro afirma que a E/S programada pode ser mais eficiente quando a espera ocupada é curta (13.7). No modelo, o polling custa a duração do atendimento, e a interrupção custa 0,017 ms por bloco.

**Configuração:** Escalonador FCFS e 8 execuções: 2 dispositivos (o disco rígido e um dispositivo rápido, sem busca nem rotação, que transfere um bloco em 0,008 ms), 2 cargas do X1 (aleatória e sequencial) e 2 modos (polling e interrupção). Medimos a porcentagem do tempo da simulação em que a CPU ficou ocupada com E/S.

**Resultados:** A tabela mostra a porcentagem de CPU gasta com E/S em cada execução.

| Dispositivo | Carga | CPU com polling (%) | CPU com interrupção (%) | Tempo total (ms) |
|---|---|---:|---:|---:|
| disco rígido | aleatória | 86,283 | 1,121 | 24.256,65 |
| disco rígido | sequencial | 99,998 | 0,836 | 32.533,04 |
| rápido | aleatória | 0,528 | 1,122 | 24.244,38 |
| rápido | sequencial | 1,074 | 2,282 | 11.918,78 |

**Evidências:** `resultados/es.csv` (linhas com `experimento=X2`); `graficos/X2_cpu.png`.

**Análise:** O custo da interrupção é o mesmo nas quatro execuções: 2.000 requisições × 0,136 ms = 272 ms. A porcentagem muda só porque o tempo total muda. No polling, o custo é a soma das durações dos atendimentos: no disco rígido com carga aleatória, a CPU passou 20.929 ms em espera ocupada, 77 vezes o custo da interrupção. Com carga sequencial o disco está saturado (ver X1), e o polling ocupou praticamente toda a CPU. No dispositivo rápido, atender 8 blocos leva 0,064 ms, e a razão entre os modos é 0,064 / 0,136 = 0,47 nas duas cargas.

O resultado segue a regra do livro: o polling compensa quando a espera é mais curta que o tratamento da interrupção. Para 8 blocos, o ponto de equilíbrio do modelo é um atendimento de 0,136 ms; o acesso mais rápido do disco rígido fora de sequência dura 4,49 ms, 33 vezes esse limite. O tempo de resposta foi igual nos dois modos, porque no modelo o custo de CPU não atrasa a E/S. Num sistema real, a CPU presa no polling deixaria de executar outros processos.

**Veredito:** CONFIRMADA

### X3 — Acesso sequencial × direto

**Hipótese:** O número de acessos por `read` deve ser praticamente o mesmo nas duas cargas: cada leitura de até 4.096 bytes acessa 1 bloco. O tempo por `read` deve ser muito maior no banco de dados: cada leitura em posição sorteada paga busca e rotação (cerca de 5 ms), enquanto no compilador a maioria das leituras pede o bloco seguinte e paga só a transferência (0,04 ms). No total por operação, o compilador deve ter mais acessos, porque abre centenas de arquivos e cada `open` lê os 3 diretórios do caminho; o banco de dados abre a tabela uma vez, e os seus `seek` não acessam o disco. O tempo médio por operação deve ficar na mesma ordem de grandeza nas duas cargas (poucos milissegundos): no compilador o custo deve se concentrar em `open`, `create` e `close`; no banco de dados, em `read` e `write`.

**Fundamentação:** No acesso sequencial, o arquivo é lido em ordem, como fazem os compiladores. No acesso direto, o arquivo é uma sequência numerada de blocos que podem ser lidos em qualquer ordem, como exigem os bancos de dados (Silberschatz, 11.2.1 e 11.2.2). A alocação contígua atende aos dois métodos: o bloco i está no endereço inicial mais i (12.4.1). A diferença aparece no disco, cujo tempo de posicionamento é a soma da busca e da latência rotacional (10.1.1). No modelo, o bloco seguinte ao último transferido não paga busca nem rotação.

**Configuração:** Sistema de arquivos com alocação contígua sobre o disco rígido, sem fila nem escalonador, e duas cargas.

- `cargas/fs_compilador.txt` (3.904 operações): 3 compilações de um projeto com 40 arquivos fonte e 15 cabeçalhos, lidos do início ao fim em pedaços de 4.096 bytes. Cada compilação grava um arquivo de saída por fonte.
- `cargas/fs_banco_dados.txt` (6.602 operações): uma tabela de 64 MiB aberta uma vez e 3.000 transações. Cada transação faz `seek` para uma posição sorteada e lê 4.096 bytes (80% dos casos) ou grava 4.096 bytes na tabela e 512 bytes num arquivo de log.

Medimos os acessos por operação (1 acesso é 1 bloco lido ou gravado) e o tempo de disco por operação.

**Resultados:** As tabelas mostram os totais de cada carga e o detalhe por operação.

| Carga | Operações | Acessos | Acessos por operação | Tempo total (ms) | Tempo por operação (ms) |
|---|---:|---:|---:|---:|---:|
| compilador | 3.904 | 5.400 | 1,38 | 11.986,65 | 3,07 |
| banco de dados | 6.602 | 3.610 | 0,55 | 19.846,96 | 3,01 |

| Carga | Operação | Execuções | Acessos por execução | Tempo por execução (ms) | Parcela do tempo total (%) |
|-----|-------|----:|----:|----:|----:|
| compilador | `open` | 600 | 3,00 | 8,20 | 41,1 |
| compilador | `read` | 1.719 | 1,00 | 1,48 | 21,3 |
| compilador | `create` | 175 | 4,00 | 11,95 | 17,4 |
| compilador | `unlink` | 80 | 4,00 | 13,69 | 9,1 |
| compilador | `write` | 726 | 1,00 | 0,91 | 5,5 |
| compilador | `close` | 600 | 0,20 | 1,05 | 5,2 |
| compilador | `mkdir` | 4 | 3,75 | 10,58 | 0,4 |
| banco de dados | `read` | 2.405 | 1,00 | 5,49 | 66,5 |
| banco de dados | `write` | 1.190 | 1,00 | 5,54 | 33,2 |
| banco de dados | `seek` | 3.000 | 0,00 | 0,00 | 0,0 |
| banco de dados | `open`, `close`, `create`, `mkdir` | 7 | 1,00 a 3,00 | 4,25 a 8,46 | 0,2 |

**Evidências:** `resultados/arquivos.csv` e `resultados/arquivos_por_operacao.csv` (linhas com `experimento=X3`); `graficos/X3_tempo_por_operacao.png`.

**Análise:** O número de acessos não distingue os dois métodos: uma leitura de 4.096 bytes acessa 1 bloco em qualquer posição. O que muda é o tempo de cada acesso. No banco de dados, toda leitura vem depois de um `seek` para uma posição sorteada e paga 4,17 ms de rotação mais 1,28 ms de busca, em média. No compilador, das 1.719 leituras, 480 são a primeira de um arquivo e custam cerca de 5,2 ms. As outras 1.239 (72%) leem o bloco seguinte e custam 0,04 ms, 137 vezes menos que uma leitura do banco de dados.

O tempo médio por operação quase igual (3,07 ms e 3,01 ms) esconde composições opostas. No compilador, as operações de diretório (`open`, `create`, `unlink`, `close` e `mkdir`) somam 73,2% do tempo, porque a carga abre 600 arquivos e cada `open` lê 3 diretórios. No banco de dados, `read` e `write` somam 99,8% do tempo, e os 3.000 `seek` não acessam o disco, o que explica o valor de 0,55 acesso por operação. Com arquivos pequenos, chegar ao arquivo custa mais que ler o conteúdo; com um arquivo grande e acesso direto, o custo é o posicionamento a cada bloco.

**Veredito:** CONFIRMADA

### X4 — Custo de resolver caminhos conforme a profundidade

**Hipótese:** O número de acessos do `open` deve crescer linearmente com a profundidade: d + 1 leituras para um arquivo a d diretórios da raiz, ou seja, de 2 acessos na profundidade 1 a 11 na profundidade 10. O tempo também deve crescer, mas bem menos que proporcionalmente. Os diretórios são criados em sequência num disco vazio, e a alocação contígua deve colocar todos em blocos vizinhos; pelo modelo, só a primeira leitura pagaria a latência rotacional (4,17 ms), e cada diretório seguinte custaria 0,04 ms.

**Fundamentação:** Num diretório em árvore, um caminho absoluto é resolvido da raiz até o arquivo, um componente por vez (Silberschatz, 11.3). Como abrir um arquivo exige percorrer os diretórios, os sistemas reais mantêm parte dessa estrutura em memória (12.2.1). O simulador não tem essa cache: a regra de custo cobra 1 leitura de bloco por diretório do caminho, inclusive a raiz.

**Configuração:** Para cada profundidade d de 1 a 10, criamos uma cadeia de d diretórios com um arquivo de 4.096 bytes no fim, e um segundo processo repete 20 vezes `open`, `read` e `close`. Medimos os acessos e o tempo de disco do `open`.

**Resultados:** Os acessos cresceram 5,5 vezes entre as profundidades 1 e 10, e o tempo, 8,5%.

| Profundidade (diretórios) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|--------------|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Acessos por `open` | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
| Tempo por `open` (ms) | 4,25 | 4,29 | 4,33 | 4,37 | 4,41 | 4,45 | 4,49 | 4,53 | 4,57 | 4,61 |

![X4: acessos e tempo do open conforme a profundidade do caminho](graficos/relatorio_X4_open.png)

**Evidências:** `resultados/arquivos_por_operacao.csv` (linhas com `experimento=X4` e `operacao=open`); `graficos/X4_open_por_profundidade.png`; `graficos/relatorio_X4_open.png`.

**Análise:** Os acessos seguem a regra de custo: uma leitura para a raiz e uma para cada diretório. O tempo segue a expressão 4,17 + 0,04 × (d + 1) ms, que reproduz os dez valores. Cada diretório acrescenta só 0,04 ms porque o alocador, num disco vazio, coloca a raiz e os d diretórios nos blocos 0 a d, todos no cilindro 0, e eles são lidos nessa ordem. Não há busca, e só a primeira leitura paga a rotação.

O experimento mede, portanto, o melhor caso de localidade. Pelo modelo, se cada diretório estivesse num cilindro diferente, cada nível custaria pelo menos 5,21 ms, e o `open` na profundidade 10 levaria cerca de 57 ms, 12 vezes o valor medido. Esse número é uma conta com os parâmetros, não uma medição. O custo de resolver um caminho depende menos do número de componentes que da posição dos diretórios no disco.

**Veredito:** CONFIRMADA

### X5 — Tabelas de arquivos abertos com vários processos

**Hipótese:** A tabela de um processo deve chegar a 3 entradas, e a soma das tabelas dos 8 processos, a 24, porque cada abertura cria uma entrada própria, com a sua posição e o seu modo. A tabela global deve ficar bem menor: no máximo 12 entradas, uma por página, mesmo com 24 aberturas simultâneas. O contador de aberturas de uma entrada global deve passar de 1 sempre que dois processos abrem a mesma página; como cada processo sorteia 3 das 12 páginas, o maior contador deve ficar entre 5 e 7, com limite teórico de 8.

**Fundamentação:** O sistema mantém duas tabelas de arquivos abertos. A tabela por processo guarda o que é próprio de cada abertura, como a posição e o modo. A tabela global guarda o que não depende do processo, como a localização do arquivo no disco, e um contador de aberturas; a entrada global é removida quando o contador chega a zero (Silberschatz, 11.1.2 e 12.2.1).

**Configuração:** Carga `cargas/fs_servidor_web.txt` (6.279 operações), em uma execução. Em cada uma de 40 rodadas, 8 processos abrem 3 páginas cada um, sorteadas entre 12, leem as páginas por inteiro e depois fecham todas. As 24 aberturas de uma rodada acontecem antes de qualquer fechamento. Medimos os valores máximos do tamanho das tabelas e do contador de aberturas.

**Resultados:** A tabela mostra os valores máximos da execução. A carga fez 960 aberturas; cada `open` custou 2,00 acessos e 4,27 ms, e cada `close`, nenhum acesso.

| Indicador (valor máximo na execução) | Valor |
|---|---:|
| Entradas na tabela global | 12 |
| Entradas na tabela de um processo | 3 |
| Soma das entradas das tabelas de processo | 24 |
| Contador de aberturas de uma entrada global | 6 |

**Evidências:** `resultados/arquivos.csv` e `resultados/arquivos_por_operacao.csv` (linhas com `experimento=X5`); `graficos/X5_tabelas.png`.

**Análise:** Os quatro valores coincidem com a hipótese. As tabelas de processo somaram 24 entradas porque cada abertura tem a sua, com posição e modo próprios; é isso que permite a vários processos ler a mesma página, cada um no seu ponto. A tabela global parou em 12, o número de páginas distintas: uma abertura repetida reutiliza a entrada existente e só incrementa o contador. No pior momento, 6 dos 8 processos tinham a mesma página aberta.

Os dois níveis evitam duplicar os dados que não dependem do processo e dão ao sistema um critério para liberar recursos. O mesmo contador sustenta o `unlink` de arquivo aberto do nosso núcleo, em que os blocos só são liberados no último `close`. O `close` não fez acessos porque a carga só lê, e a regra de custo só grava o diretório pai quando os metadados mudaram.

**Veredito:** CONFIRMADA

### X8 — DMA e buffering (M3)

**Hipótese:** Na parte de CPU, o custo do DMA deve ser constante por requisição (0,018 ms), qualquer que seja o tamanho, e o da interrupção deve crescer linearmente com o número de blocos (0,017 ms por bloco). Com 1 bloco, os dois modos devem ficar praticamente empatados, com o DMA ligeiramente acima; com 256 blocos, a interrupção deve custar cerca de 240 vezes mais. O polling deve ter o maior custo em todos os tamanhos e crescer bem menos que a interrupção, porque o tempo mecânico domina o atendimento. Na parte de buffering, o segundo buffer deve reduzir o tempo total, porque permite gerar um bloco enquanto o anterior é gravado: com um buffer, cada bloco custa a soma dos tempos de produção e de gravação; com dois, o maior dos dois tempos. O ganho deve ser máximo com velocidades iguais, caso em que o tempo total deve cair para cerca da metade. O terceiro buffer não deve trazer ganho relevante, porque os tempos são constantes. Com o dispositivo de 8,0 ms, o produtor deve ficar bloqueado na maior parte do tempo em qualquer configuração.

**Fundamentação:** Na E/S por interrupção, a CPU é interrompida a cada bloco e copia os dados. Com o DMA, ela só programa a controladora, que transfere os dados direto para a memória e gera uma interrupção no fim (Silberschatz, 13.2.3). O livro recomenda reduzir as interrupções com transferências grandes e usar o DMA para tirar a cópia da CPU (13.7). O buffering compensa a diferença de velocidade entre quem produz e quem consome os dados; com dois buffers, o produtor enche um enquanto o outro é gravado (13.4.2). No modelo, o custo de CPU de uma requisição de n blocos é n × 0,017 ms na interrupção e 0,018 ms no DMA, e um buffer só fica livre quando a gravação do seu bloco termina.

**Configuração:** O experimento tem duas partes.

- **CPU:** escalonador FCFS, disco rígido e 1.000 requisições aleatórias, com uma chegada a cada 40 ms. Variamos o tamanho da requisição (1, 8, 64 e 256 blocos) e o modo (polling, interrupção e DMA), em 12 execuções. Medimos a porcentagem do tempo em que a CPU ficou ocupada com E/S.
- **Buffering:** um produtor gera 500 blocos, um a cada 2,0 ms, e um dispositivo grava um bloco em 0,5, 2,0 ou 8,0 ms, com 1, 2 ou 3 buffers de um bloco, em 9 execuções. Medimos o tempo total, o tempo de bloqueio do produtor e a utilização do dispositivo.

**Resultados:** A primeira tabela mostra a CPU gasta com E/S em cada modo, e a segunda, o buffering.

| Blocos por requisição | CPU com polling (%) | CPU com interrupção (%) | CPU com DMA (%) | Resposta média (ms) |
|---:|---:|---:|---:|---:|
| 1 | 25,1715 | 0,0423 | 0,0448 | 12,30 |
| 8 | 25,8677 | 0,3383 | 0,0448 | 12,71 |
| 64 | 31,4371 | 2,7059 | 0,0448 | 16,16 |
| 256 | 50,5224 | 10,8204 | 0,0448 | 31,87 |

| Gravação de um bloco (ms) | Buffers | Tempo total (ms) | Bloqueio do produtor (ms) | Utilização do dispositivo (%) |
|---:|---:|---:|---:|---:|
| 0,5 | 1 | 1.250,0 | 249,5 | 20,00 |
| 0,5 | 2 | 1.000,5 | 0,0 | 24,99 |
| 0,5 | 3 | 1.000,5 | 0,0 | 24,99 |
| 2,0 | 1 | 2.000,0 | 998,0 | 50,00 |
| 2,0 | 2 | 1.002,0 | 0,0 | 99,80 |
| 2,0 | 3 | 1.002,0 | 0,0 | 99,80 |
| 8,0 | 1 | 5.000,0 | 3.992,0 | 80,00 |
| 8,0 | 2 | 4.002,0 | 2.988,0 | 99,95 |
| 8,0 | 3 | 4.002,0 | 2.980,0 | 99,95 |

![X8: CPU gasta com E/S conforme o tamanho da requisição e o modo de conclusão](graficos/relatorio_X8_cpu.png)

**Evidências:** `resultados/es.csv` (linhas com `experimento=X8`); `resultados/buffering.csv`; `graficos/X8_cpu.png`; `graficos/X8_buffering.png`; `graficos/relatorio_X8_cpu.png`.

**Análise:** Na parte de CPU, os valores reproduzem as fórmulas do modelo. O DMA gastou 1.000 × 0,018 ms = 18 ms de CPU em todos os tamanhos. A interrupção gastou 17 ms com 1 bloco e 4.352 ms com 256, uma razão de 241,5 para o DMA. Com 1 bloco, o DMA custou 5,9% mais, porque programar a controladora não compensa para um único bloco; a partir de 2 blocos ele é mais barato. O polling teve o maior custo em todos os tamanhos e só dobrou (de 25,17% para 50,52%), porque esse valor é a ocupação do disco, dominada pelo tempo mecânico.

Na parte de buffering, com 1 buffer o tempo total é 500 × (2,0 + c), em que c é o tempo de gravação: a produção e a gravação nunca se sobrepõem. Com 2 buffers, as duas ocorrem ao mesmo tempo, e o tempo total passa a ser 500 vezes o maior dos dois tempos, mais uma vez o menor. O ganho foi máximo com velocidades iguais (de 2.000,0 ms para 1.002,0 ms), caso em que a utilização do dispositivo subiu de 50,0% para 99,8%. O terceiro buffer não mudou o tempo total em nenhum caso: com tempos constantes, um buffer a mais só adianta trabalho do lado mais rápido. Com gravação de 8,0 ms, o produtor ficou bloqueado 79,8% do tempo com 1 buffer e 74,7% com 2. Quando o dispositivo é o gargalo, o buffering não elimina a espera.

**Veredito:** CONFIRMADA

## 4. Relação com sistemas reais

**Escalonamento de disco (X1).** O Linux deixa escolher o escalonador de cada dispositivo no arquivo `/sys/block/<dispositivo>/queue/scheduler`, entre `mq-deadline`, `bfq`, `kyber` e `none`. O `none` não reordena as requisições, como o FCFS do simulador. O `mq-deadline` atende lotes em ordem crescente de setor e dá a cada requisição um prazo para começar a ser atendida, o que evita a inanição que vimos no SSTF. O `bfq` divide o disco entre os processos e privilegia a latência das aplicações interativas, ao custo de mais CPU por requisição (1,9 µs contra 0,7 µs, segundo a documentação). Em SSDs e NVMe, que não têm partes mecânicas, reordenar a fila rende pouco, e a documentação do kernel registra que o gargalo passou do dispositivo para o sistema operacional. Em Windows, Linux e macOS, os discos atuais também reordenam os comandos na própria controladora (Silberschatz, 10.4.6).

**Polling, interrupção e DMA (X2 e X8).** A inversão do X2 corresponde ao que o Linux faz na rede com o NAPI: depois da primeira interrupção, o driver mantém as interrupções mascaradas, e o kernel consulta o dispositivo até acabar o trabalho pendente. O atendimento de interrupções em duas partes existe nos sistemas reais, com o softirq no Linux e a DPC no Windows. A atividade prática da disciplina mede os bytes transferidos por interrupção do disco no Linux, no Windows e no macOS, e esse número evidencia o DMA: uma interrupção encerra uma transferência inteira, como no X8.

**Buffering (X8).** No Linux, uma escrita vai primeiro para a memória, e threads do kernel gravam as páginas alteradas periodicamente. Quando o volume de páginas alteradas atinge o limite `dirty_ratio`, o próprio processo que escreve passa a gravar os dados. É o bloqueio do produtor do X8 em escala maior: o buffer absorve a diferença de ritmo por um tempo, mas a vazão de longo prazo é a do dispositivo. No macOS, o `fsync()` não esvazia o cache interno do disco, o que exige `F_FULLFSYNC`, como mostra a atividade prática.

**Acesso sequencial e direto (X3).** Os sistemas reais ampliam a vantagem do acesso sequencial com a leitura antecipada, em que o sistema lê os blocos seguintes antes de eles serem pedidos (Silberschatz, 12.6.2). A carga do banco de dados reproduz um padrão comum, em que cada alteração na tabela é acompanhada de um acréscimo a um arquivo de log.

**Resolução de caminhos (X4).** No Linux, a resolução passa por uma cache de entradas de diretório (dcache), que guarda o nome, o diretório pai e o inode de cada componente e só consulta o sistema de arquivos quando o nome não está em memória. Num sistema assim, só a primeira das 20 aberturas do X4 leria os diretórios. Windows, Linux e macOS usam diretórios em árvore, e o custo por componente vale para os três.

**Tabelas de arquivos abertos (X5).** No Linux, o `open` cria uma estrutura `file`, que entra na tabela de descritores do processo e aponta para o inode. São três níveis (descritor, arquivo aberto e inode), contra os dois do SimES, e a diferença aparece quando um descritor é duplicado com `dup()` e passa a compartilhar a posição com o original. Na remoção de um arquivo aberto, o Linux e o macOS removem o nome e mantêm os dados enquanto houver um descritor aberto, como o nosso `unlink`. O Windows recusa a exclusão de um arquivo em uso.

## 5. Limitações do simulador

O simulador é determinístico e usa custos fixos. As simplificações que mais pesam nas conclusões são:

- **Disco.** A busca cresce de forma linear com a distância, e todo acesso fora de sequência paga 4,17 ms de rotação. Os escalonadores só reduzem a busca, e foi essa parcela fixa de rotação que limitou a 45% o ganho de tempo nas rajadas. Num disco real, a espera pela rotação varia e é quase tão grande quanto a busca média (Silberschatz, 10.4.6).
- **Fila.** O disco atende uma requisição por vez, sem fila interna, e o simulador não junta requisições vizinhas, como faz o Linux.
- **CPU.** Os custos de interrupção, cópia e DMA são fixos, e o tempo de CPU não atrasa a E/S nem disputa com outros processos. O modelo também ignora o custo de preparar os buffers do DMA, de modo que o valor do X8 é um limite inferior.
- **Sem cache.** Cada `open` relê os diretórios, e cada `read` vai ao disco. O X4 mede o custo de um caminho nunca visto; num sistema real, as aberturas repetidas custariam muito menos. Também não há leitura antecipada, que aumentaria a vantagem do acesso sequencial no X3.
- **Metadados e tabelas.** Cada diretório ocupa um bloco, não há journaling, e os metadados do arquivo ficam no bloco do diretório pai. As tabelas de arquivos abertos têm dois níveis e não representam `dup()` nem `fork()`.
- **Buffering e cargas.** O produtor e o dispositivo têm tempos constantes, e por isso o X8 não mede a função do buffer de absorver rajadas. As cargas são sintéticas, e cada configuração roda uma vez, sem variância nem intervalo de confiança.

## 6. Conclusões

1. **Reordenar a fila só rende quando há fila.** Com cerca de uma requisição pendente, o SSTF reduziu o deslocamento em 13,5% e 20,6%; com 50 pendentes, em 93,7%.
2. **Menos deslocamento não é menos tempo na mesma proporção.** Nas rajadas, a rotação fixa limitou a 45% o ganho de tempo. Perto da saturação, uma redução de 20,6% no deslocamento reduziu o tempo de resposta em 58,1%.
3. **Eficiência e justiça competem.** Na carga concentrada, o SSTF teve a menor resposta média e a maior espera, e o SCAN foi pior que o FCFS. Os dois resultados justificam o LOOK e os prazos do `mq-deadline`.
4. **O melhor modo de conclusão depende do dispositivo.** O polling ocupou 86% da CPU no disco rígido e custou menos da metade da interrupção no dispositivo rápido. O DMA tornou o custo de CPU independente do tamanho da requisição.
5. **No sistema de arquivos, acessos e tempo medem coisas diferentes.** No X4, os acessos do `open` cresceram 5,5 vezes, e o tempo, 8,5%. No X3, o `read` fez 1 acesso nas duas cargas e levou 3,7 vezes mais tempo no acesso direto. O que define o tempo é a posição dos blocos no disco.
6. **Compartilhar e desacoplar têm limites.** A tabela global ficou em 12 entradas para 24 aberturas simultâneas. O segundo buffer reduziu o tempo total em até 49,9%, e o terceiro não trouxe ganho.

## 7. Referências

- SILBERSCHATZ, A.; GALVIN, P. B.; GAGNE, G. *Operating System Concepts*. 9. ed. Wiley, 2013.
- MÓR, F. N. *Gestão de E/S* e *Gestão de Arquivos e Sistemas de Arquivos*. Slides da disciplina de Sistemas Operacionais, PUCRS, 2026/II.
- MÓR, F. N. *Arquivos e E/S na prática*. Roteiro da atividade prática em aula, PUCRS, 2026/II.
- MÓR, F. N. *SimES: código base do trabalho prático*. Disponível em: https://github.com/ProfessorFilipo/Aulas_SisOp/tree/main/Trabalho_IO_2026II
- THE LINUX KERNEL DOCUMENTATION. Páginas consultadas em 25 nov. 2026:
  - *Deadline IO scheduler tunables*: https://docs.kernel.org/block/deadline-iosched.html
  - *BFQ (Budget Fair Queueing)*: https://docs.kernel.org/block/bfq-iosched.html
  - *Switching Scheduler*: https://docs.kernel.org/block/switching-sched.html
  - *Multi-Queue Block IO Queueing Mechanism*: https://docs.kernel.org/block/blk-mq.html
  - *NAPI*: https://docs.kernel.org/networking/napi.html
  - *Pathname lookup*: https://docs.kernel.org/filesystems/path-lookup.html
  - *Overview of the Linux Virtual File System*: https://docs.kernel.org/filesystems/vfs.html
  - *Documentation for /proc/sys/vm/*: https://docs.kernel.org/admin-guide/sysctl/vm.html

## 8. Declaração de autoria e uso de IA

**Quem fez o quê:** Eduardo Matte Zanardo dos Santos implementou o núcleo (N2 e N3) e o módulo M3. Henrique Ramos Mayer executou os testes e os experimentos, gerou os gráficos, organizou o repositório e preparou o relatório.

**Uso de ferramentas de IA:**

| Ferramenta | Finalidade | Onde foi usada (arquivos ou seções) |
|------|--------------------|-------------|
| Claude Code (Anthropic) | Execução dos testes, dos experimentos e dos gráficos no computador de um integrante, com os scripts fornecidos. Redação do relatório em Markdown, revisada pelo integrante. Depois da primeira versão, ajustes ao longo do texto, melhoria das tabelas e dos gráficos e conferência dos números com os CSVs. Conversão do relatório de Markdown para LaTeX e PDF. | `RELATORIO.md` (todas as seções); pasta `latex/`; `graficos/relatorio_*.png`; `grupo.json` (link do repositório) |
| Claude Sonnet 5.5 (Anthropic) | Validação da implementação já escrita pelo integrante. | `simes/es/escalonadores.py`, `simes/es/cpu.py`, `simes/es/buffering.py`, `simes/arquivos/sistema.py` |
