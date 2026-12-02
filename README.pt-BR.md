# Bank Queue Manager

Gerenciador de filas bancárias que chama os clientes na ordem exigida pelas leis brasileiras de prioridade e, com um ciclo anti-inanição 2:1, impede que o cliente convencional espere indefinidamente. Os guichês chamam e finalizam atendimentos por um painel web; uma tela estilo "TV de banco" mostra a senha atual e as três filas.

Projeto universitário da unidade curricular Programação de Soluções Computacionais, avaliação A3: sistema de gerenciamento de filas bancárias com prioridades legais.

![Chamadas no painel de atendimento: o último cliente 80+, depois padrão, padrão e convencional (velocidade 2x)](docs/assets/pt/demo.gif)

[Read in English](README.md)

App online: [bank-queue-manager.streamlit.app](https://bank-queue-manager.streamlit.app/?lang=pt) · Slides: [PDF](docs/pt/slides.pdf) · Relatório: [PDF](docs/pt/relatorio.pdf)

[![tests](https://github.com/brunocmg/bank-queue-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/brunocmg/bank-queue-manager/actions/workflows/ci.yml)

## Enunciado

A especificação do projeto pede um sistema de fila bancária em Python que:

- Divida os clientes em três níveis: 80 anos ou mais (Lei 13.466/2017), prioridade padrão (idosos de 60 a 79 anos, gestantes, lactantes, pessoas com criança de colo, pessoas com deficiência, pessoas com obesidade, Lei 10.048/2000, e autistas, Lei 12.764/2012) e convencional.
- Mantenha cada nível em um `collections.deque` (FIFO, O(1) nas duas pontas).
- Use uma regra de escalonamento que evite a inanição da fila convencional.
- Guarde clientes e chamadas em um banco PostgreSQL.
- Gere clientes de teste com Faker e `random.choices` (15% 80+, 35% prioridade padrão, 50% convencional).
- Ofereça uma interface em Streamlit com painel de chamadas e console do guichê.

### Mudança em relação à especificação

A especificação sugere um rodízio ponderado 3:2:1 entre as três filas. A Lei 13.466/2017 dá a quem tem 80 anos ou mais prioridade **sobre** os demais grupos prioritários, e um rodízio faria um cliente 80+ esperar atrás de clientes de prioridade padrão. Por isso a equipe implementou:

1. **80+: prioridade absoluta.** Sempre chamados primeiro, por ordem de chegada. Chamá-los não mexe no ciclo abaixo.
2. **Prioridade padrão e convencional: ciclo 2:1.** Até 2 chamadas de prioridade padrão, depois 1 convencional. Uma fila vazia é pulada, então nenhuma chamada é desperdiçada.

## Arquitetura

```mermaid
flowchart LR
    UI["App Streamlit<br/>(app/)"] --> QM["QueueManager<br/>3 deques"]
    QM --> SCH["schedule_next()<br/>80+ primeiro, depois 2:1"]
    QM --> REPO["PostgresRepository"]
    REPO -- "SQL / funções" --> DB[("PostgreSQL no Neon<br/>filas · posição do ciclo 2:1<br/>call_customer · finish_service")]
```

| Camada | Pasta | Responsabilidade |
|---|---|---|
| Interface | `app/`, `streamlit_app.py` | Páginas Início, Painel de atendimento e Banco de dados, em português ou inglês (`app/i18n.py`) |
| Domínio | `bank_queue/core/` | `Customer`, `PriorityLevel`, `schedule_next()`, `QueueManager`. Sem código de banco ou de Streamlit |
| Infraestrutura | `bank_queue/infra/` | Única camada que conversa com o banco; devolve objetos de domínio |
| Dados de demonstração | `bank_queue/demo/` | `CustomerFactory` (Faker, pt_BR) |
| Banco | `db/` | Salas, tabelas, índices e as funções `call_customer` / `finish_service` |

Decisões importantes:

- **Salas.** Todo cliente e todo atendimento pertencem a uma sala. A demo pública dá a cada visitante uma sala própria (veja [Demo pública](#demo-pública-uma-sala-por-visitante)); uma agência de verdade usa a sala única `main`.
- **A posição do ciclo 2:1 fica no banco**, na sala. O `QueueManager` lê a posição a cada sincronização e salva a nova na mesma transação da chamada. Assim o ciclo sobrevive a reinícios e novos deploys e é o mesmo para todos os guichês e servidores.
- **Chamadas são transações no PostgreSQL.** `call_customer` confere se o guichê está livre e se o cliente ainda está aguardando, marca o cliente como em atendimento, avança o ciclo e abre o registro de atendimento numa única função. Dois guichês não chamam o mesmo cliente, e um índice único parcial permite só um atendimento aberto por guichê em cada sala, mesmo com vários servidores.
- **Checagem otimista do ciclo.** O app envia a posição que leu e a nova; se outro guichê mexeu no ciclo nesse meio-tempo, o banco recusa a chamada e o operador só precisa clicar de novo.
- **Se o banco recusar uma chamada**, o cliente volta para o início da fila e os contadores do ciclo são restaurados.
- **A connection string nunca sai do servidor** (`.env` localmente, *Secrets* no Streamlit Cloud).

Diagrama de classes: [docs/pt/diagrama-de-classes.png](docs/pt/diagrama-de-classes.png). Mais detalhes em [docs/architecture.md](docs/architecture.md) (em inglês).

### Demo pública: uma sala por visitante

Um link público com um banco compartilhado tem dois problemas: qualquer pessoa pode esvaziar ou lotar a fila, e o teste de um visitante muda o que o próximo vê. Uma senha resolveria, mas aí ninguém conseguiria experimentar o app.

Por isso, no modo demonstração (o padrão, `APP_MODE=demo`):

1. Quando alguém abre o app, ele cria no banco uma **sala** para aquela sessão do navegador e a preenche com **100 clientes** que chegaram ao longo da última hora.
2. O visitante chama, finaliza, gera e reinicia à vontade, mas toda consulta e toda função SQL filtram pela sala: ninguém vê nem muda a fila de outra pessoa. Cada sala tem suas próprias senhas e seus próprios guichês.
3. **Recarregar a página (F5) abre uma nova sessão do Streamlit e, com ela, uma nova sala com 100 clientes.**
4. Salas paradas há mais de 2 horas são apagadas (com seus clientes e atendimentos), e o banco guarda no máximo 200 salas de demonstração, então ele não cresce. Cada sala aceita no máximo 300 pessoas aguardando.
5. O painel para de atualizar depois de 15 minutos sem interação (o botão **Retomar** volta a atualizar), para que uma aba esquecida não fique consultando o banco e mantendo o Neon acordado.

Para uma agência de verdade, use `APP_MODE=branch`: todos compartilham a sala `main`, e a `OPERATOR_PASSWORD`, se definida, é exigida antes de chamar, finalizar ou mudar dados.

### Por que Neon em vez de Supabase

A versão apresentada em aula usava Supabase ([original-submission/](original-submission/)). Para uma demo de portfólio, que as pessoas abrem semanas depois, isso era um problema: no momento em que este texto foi escrito, o plano gratuito do Supabase **pausa o projeto depois de cerca de uma semana sem atividade**, e ele fica fora do ar até alguém reativá-lo pelo painel. O plano gratuito do Neon também suspende um banco ocioso, mas só o processamento, e ele **volta sozinho na próxima conexão**, com um pequeno atraso. O pool de conexões testa cada conexão antes de usá-la, então o primeiro visitante depois de uma pausa recebe a página funcionando em vez de um erro.

A troca só mexeu em `bank_queue/infra/` e `db/`. A regra de escalonamento, o gerenciador de filas e as páginas não mudaram, e é para isso que serve a camada Repository.

## Tecnologias

| Componente | Versão | Função |
|---|---|---|
| Python | 3.12 (CI) | Linguagem |
| Streamlit | 1.68.0 | Interface web |
| PostgreSQL (Neon) | 17 | Banco de dados |
| psycopg / psycopg-pool | 3.3.9 / 3.3.3 | Driver do banco e pool de conexões |
| pandas | 3.1.2 | Tabelas da página Banco de dados |
| Faker | 40.63.0 | Clientes de demonstração (pt_BR) |
| pytest | 9.2.0 | Testes |
| GitHub Actions | - | Roda os testes contra PostgreSQL 17 a cada push |

## Funcionalidades

| Página | O que faz |
|---|---|
| Início | Clientes aguardando por nível, número de chamadas e explicação da ordem de chamada |
| Painel de atendimento | Senha atual, as três filas, espera média e a próxima vez no ciclo, atualizados a cada 5 s (pausa depois de 15 min parado na demo). Escolha o guichê e use **Chamar próximo** / **Finalizar atendimento** |
| Banco de dados | Tabelas de clientes e atendimentos (CPF mascarado), gerar clientes de demonstração, reiniciar a demonstração (volta a 100) |
| Todas as páginas | Seletor **PT / EN** na barra lateral. Um link pode abrir o app num idioma com `?lang=pt` ou `?lang=en`, e o F5 mantém a escolha |

| Início | Painel de atendimento | Banco de dados |
|---|---|---|
| ![Início](docs/assets/pt/home.png) | ![Painel](docs/assets/pt/panel.png) | ![Banco de dados](docs/assets/pt/database.png) |

A demo pública não tem senha: cada visitante trabalha na própria sala (veja [Demo pública](#demo-pública-uma-sala-por-visitante)).

## Como rodar

1. Crie um projeto gratuito no [Neon](https://neon.tech) e copie a connection string **pooled** (Dashboard → Connect).
2. Copie `.env.example` para `.env` e preencha `DATABASE_URL`.
3. Instale, crie as tabelas e inicie:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/init_db.py
streamlit run streamlit_app.py
```

O `init_db.py` pode ser rodado de novo depois de atualizar o código: ele cria o que falta e mantém os dados. Se algum dia falhar num banco antigo, `python scripts/init_db.py --reset` apaga e recria tudo (apaga todos os dados).

No modo demonstração o app preenche a sala de cada visitante sozinho. No modo agência (`APP_MODE=branch`), adicione clientes à sala compartilhada com `python scripts/seed_customers.py 50`.

Qualquer PostgreSQL 13+ funciona; o Neon é só o que a demo pública usa.

**Streamlit Community Cloud:** arquivo principal `streamlit_app.py`, Python 3.12 e `DATABASE_URL` em *Secrets* (mais `APP_MODE` e `OPERATOR_PASSWORD` no modo agência).

## Testes

```bash
pytest
```

46 testes. 33 rodam em memória (regra de escalonamento, gerenciador de filas com repositórios falsos, fábrica de clientes, traduções). 13 rodam as funções SQL, as salas e o ciclo salvo contra um PostgreSQL de verdade, num schema descartável; defina `TEST_DATABASE_URL` para rodá-los localmente. O CI roda os 46 contra PostgreSQL 17.

| Cenário | Resultado esperado |
|---|---|
| 4 pessoas 80+, 3 padrão, 3 convencionais | 80+, 80+, 80+, 80+, padrão, padrão, convencional |
| Um cliente 80+ chega no meio do ciclo | É chamado em seguida; o ciclo continua de onde parou |
| 100 clientes de prioridade padrão e 1 convencional | O convencional é a 3ª chamada |
| 200 filas aleatórias (pico de prioritários) | Depois que a fila 80+ esvazia, nunca mais de 2 chamadas seguidas sem um convencional |
| O banco recusa uma chamada | O cliente volta para o início da fila e os contadores são restaurados |
| Dois guichês chamam o mesmo cliente | A segunda chamada falha |
| Um guichê chama enquanto ainda atende alguém | Recusado até o atendimento ser finalizado |
| Clientes inseridos fora de ordem | Carregados por ordem de chegada; só os que estão aguardando |
| Duas salas de demonstração | Nenhuma vê, chama ou apaga os clientes da outra; o guichê 1 pode estar ocupado nas duas |
| Sala parada há 3 horas | Apagada pela limpeza; a sala `main` nunca é |
| O app reinicia depois de 2 chamadas de prioridade padrão | A próxima chamada é o convencional (ciclo lido do banco) |
| Dois servidores chamam com o mesmo ciclo desatualizado | A segunda chamada é recusada e desfeita |
| Textos em português e inglês | Mesmas chaves e variáveis nos dois; todo erro do banco e todo motivo legal tem tradução |

## Resultados

Simulação com 500 clientes aguardando ao mesmo tempo (o pior caso para a inanição), 20 sorteios por cenário, comparando o ciclo 2:1 com uma fila de prioridade comum (sempre atende o nível mais alto primeiro). As posições são números de chamada; quanto menor, melhor. Rode com `python scripts/simulate.py`.

| Mistura de chegada (80+/padrão/convencional) | Regra | 1º convencional chamado na | Posição média do convencional | Posição média do padrão | Maior sequência sem chamar convencional* |
|---|---|---|---|---|---|
| 15/35/50 (do projeto) | Prioridade comum | 253 | 376 | 165 | 190 |
| 15/35/50 (do projeto) | **80+ primeiro + 2:1** | **80** | **346** | 208 | **3** |
| 15/70/15 (pico de prioritários) | Prioridade comum | 424 | 462 | 250 | 366 |
| 15/70/15 (pico de prioritários) | **80+ primeiro + 2:1** | **80** | **194** | 310 | **3** |

\* Depois que a fila 80+ esvazia; pior valor nos 20 sorteios. O 3 é a distância entre números de chamada, ou seja, no máximo 2 chamadas vão para outros clientes no meio.

## Análise

- **A inanição tem limite.** Quando não há ninguém com 80+ aguardando, um cliente convencional é chamado pelo menos a cada 3 chamadas, seja qual for o tamanho da fila prioritária. Na fila de prioridade comum, o mesmo cliente chegou a esperar 366 chamadas.
- **A primeira chamada convencional (~80) é a fila 80+.** Quem tem 80 anos ou mais tem prioridade absoluta por definição, então o convencional espera todos eles.
- **O custo cai sobre a prioridade padrão, e é moderado.** Na mistura do projeto, a posição média deles vai de 165 para 208; num pico de prioritários, de 250 para 310. Eles continuam sendo chamados duas vezes mais que os convencionais.
- **O ciclo faz mais diferença nos picos.** Com 70% de chegadas de prioridade padrão, a posição média do convencional cai de 462 para 194.

## Limitações

- A simulação coloca os 500 clientes na fila de uma vez; ela não modela chegadas ao longo do tempo nem a duração do atendimento.
- A demo não tem login. No modo agência, a `OPERATOR_PASSWORD` é uma senha única compartilhada por todos os guichês.
- Uma sala de demonstração dura só enquanto a sessão do navegador: fechar ou recarregar a aba recomeça do zero (de propósito).
- Enquanto o visitante interage com o painel, ele consulta o banco a cada 5 s, o que mantém o Neon acordado (no máximo 15 minutos depois do último clique).
- Um pico de clientes 80+ continua atrasando todos os outros. Isso segue a lei, mas não há limite superior.
- Depois que o Neon suspende o banco, a primeira requisição demora um pouco mais enquanto ele volta.

## Próximos passos

- Login individual por operador e registro de quem chamou quem.
- Um totem ou página no celular para o cliente entrar na fila.
- Simular chegadas ao longo do tempo e medir a espera em minutos por nível.

## O que mudou depois da apresentação

A versão apresentada em aula está guardada sem alterações em [original-submission/](original-submission/), com o README, o relatório, os slides e o diagrama de classes originais, em português. Esta versão:

- Traduz o código, as pastas e a documentação para o inglês e coloca um seletor PT / EN na interface (português por padrão, já que é feita para agências brasileiras).
- Troca o Supabase pelo Neon (veja [Por que Neon em vez de Supabase](#por-que-neon-em-vez-de-supabase)) e o SDK do Supabase por SQL puro com psycopg.
- Reorganiza o código em camadas (`core`, `infra`, `app`), e as páginas deixam de consultar o banco diretamente.
- Troca a senha de operador da demo pública por uma sala por visitante (100 clientes, que voltam no F5).
- Guarda a posição do ciclo 2:1 no banco, para sobreviver a reinícios e valer para todos os servidores.
- Inclui os status de cliente que faltavam, senhas sequenciais, o índice de um atendimento aberto por guichê e a espera média calculada no SQL.
- Inclui testes de integração para as funções SQL, CI no GitHub Actions e o script de simulação.

## Estrutura do repositório

```
.
├── README.md
├── README.pt-BR.md
├── streamlit_app.py        ponto de entrada
├── app/                    páginas do Streamlit, i18n.py (textos PT/EN), static/panel.html
├── bank_queue/
│   ├── core/               models.py, scheduler.py, queue_manager.py
│   ├── infra/              db.py, repository.py
│   └── demo/               customer_factory.py
├── db/                     schema.sql, seed.sql, reset.sql
├── scripts/                init_db.py, seed_customers.py, simulate.py
├── tests/                  testes unitários + integration/ (PostgreSQL)
├── docs/
│   ├── architecture.md
│   ├── en/                 relatório, slides e diagrama de classes (inglês)
│   ├── pt/                 relatório, slides e diagrama de classes (português)
│   └── assets/en, assets/pt  prints e GIF em cada idioma
└── original-submission/    versão apresentada em aula (Supabase, em português) com relatório, slides e diagrama
```

## Documentação

- [Arquitetura](docs/architecture.md) (em inglês)
- [Relatório](docs/pt/relatorio.pdf) ([.docx](docs/pt/relatorio.docx)) · [Slides](docs/pt/slides.pdf) ([.pptx](docs/pt/slides.pptx)) · [Diagrama de classes](docs/pt/diagrama-de-classes.png) ([.drawio](docs/pt/diagrama-de-classes.drawio))
- Entrega original: [relatório](original-submission/Documentação/Relatório%20Técnico%20-%20Sistema%20de%20Gerenciamento%20de%20Filas%20Bancárias%202.0.pdf) · [slides](original-submission/Documentação/Projeto_A3_Filas_Bancarias%20-%202.0.pptx) · [diagrama de classes](original-submission/Documentação/Diagrama%20de%20sergio.drawio) · [enunciado](original-submission/Documentação/A3%20-%20sergio.pdf)

## Autores

- Alexandre Mascarenhas
- Bruno Da Silva
- Bruno Gomes
- Cauã Praxedes
- Diogo Messias
- Gustavo Ventura
- Tayná Muniz

Desenvolvido originalmente em [Cauapm/A3---Sergio](https://github.com/Cauapm/A3---Sergio). Este repositório, a tradução e a migração para o Neon são mantidos por Bruno Gomes.

## Observações

- Todos os nomes e CPFs de clientes são fictícios, gerados com Faker.
- A `DATABASE_URL` precisa ficar só no servidor (`.env` localmente, *Secrets* no Streamlit Cloud). Nunca faça commit dela.
- A demo pública usa um banco Neon próprio, só com dados de demonstração. Cada visitante recebe uma sala descartável.
- Licença [MIT](LICENSE).
