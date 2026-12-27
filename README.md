# Z Flow Studio

![Painel do Z Flow Studio](painel.jpg)

Estúdio local de vídeo e programação de conteúdo em português. Projeto vinculado ao [Oi Connect no Lovable](https://lovable.dev/projects/3ddd7fea-6a43-4f49-8172-48bbad82dd75). O histórico original foi preservado. Este pacote requer Python e FFmpeg. Não use npm para iniciá-lo.

## Instalação automática no Windows

Abra [Instalar_ZFlow.bat](Instalar_ZFlow.bat) no GitHub, escolha baixar o arquivo bruto e execute-o no Windows. Se faltarem Python 3.12 ou FFmpeg, o instalador tenta obtê-los pelo WinGet, aceitando os termos dos pacotes e da fonte. Depois extrai a versão f561674 em %LOCALAPPDATA%\ZFlowStudio, cria um ambiente virtual e chama Iniciar.bat. Para reabrir com os mesmos dados, use o mesmo instalador. O diretório de dados é %LOCALAPPDATA%\ZFlowStudio\data. Não há atualização automática. Mantenha o terminal aberto.

## Windows com instalação manual

1. Instale Python 3.12 com o launcher py e FFmpeg com FFprobe, libx264 e libass no PATH. Em computadores com winget, use os comandos abaixo e reabra o terminal.
2. [Baixe o ZIP da main](https://github.com/vitor214ds-create/oi-connect/archive/refs/heads/main.zip), extraia em uma pasta privada com espaço livre e abra **Iniciar.bat**. A primeira instalação precisa de internet.
3. Acesse http://127.0.0.1:8000, crie uma conta local e guarde o código de recuperação. Ele aparece uma só vez.

~~~powershell
winget install --id Python.Python.3.12
winget install --id Gyan.FFmpeg
~~~

## Linux e macOS

Instale Python 3.12, FFmpeg, fontes DejaVu e suporte a ambientes virtuais. Dentro da pasta extraída execute

~~~sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python start.py
~~~

## Primeiro vídeo

Em **Importar vídeos**, selecione arquivos autorizados e confirme o direito de uso. Para retomar um envio interrompido selecione o mesmo arquivo. Em **Biblioteca**, marque os vídeos. Em **Estúdio de edição**, aplique o modelo, configure marca, corte e legendas e gere a prévia. Salve os ajustes antes de ativar a automação de importação. Exporte e acompanhe **Fila de processamento**. Baixe o MP4 ou clique em **Programar**. Selecione os destinos, horários e fuso, revise a prévia e confirme o lote. A modalidade assistida exige publicar pessoalmente e registrar a conclusão. Uma confirmação manual fica separada da confirmação pela API.

O servidor e o worker precisam ficar ligados, inclusive com a aba fechada. Não suspenda o computador. O modo local não cria hospedagem online. Não exponha a porta à internet.

- [Instalação, custos e recuperação](DEPLOYMENT.md)
- [Vincular redes e configurar permissões](REDES.md)
- [Evidências de testes](TEST_REPORT.md)
- [Limitações](KNOWN_ISSUES.md)
- [Retomada](RESUME.md)

## Prévia no Lovable

Abra [Oi Concept Crafters](https://lovable.dev/projects/3ddd7fea-6a43-4f49-8172-48bbad82dd75) no editor. A prévia estática permite navegar pelas 18 áreas sem login, com biblioteca vazia e ajustes temporários. O [editor rápido](https://id-preview--3ddd7fea-6a43-4f49-8172-48bbad82dd75.lovable.app/static/studio.html) permite cortar, enquadrar e exportar um vídeo com perfil e chamada, sem upload. Mantenha a aba ativa até baixar o arquivo MP4 ou WebM. Não há acesso à biblioteca do computador ou publicação automática nessa prévia. Para verificar a prévia localmente use npm install e npm run dev. Para operação completa siga o modo Python acima.

### Atualização do instalador

Feche a versão anterior antes de iniciar a nova. O instalador mantém as pastas de código separadas e reutiliza os dados de %LOCALAPPDATA%\\ZFlowStudio\\data. Se já configurou credenciais em .env, mantenha sua cópia privada e configure a nova pasta antes de reativar envios automáticos. Não compartilhe o arquivo. Se usava outra pasta de dados, siga DEPLOYMENT.md para backup e recuperação.

## Recursos opcionais

Veja [IA local](AI.md), [login Google](GOOGLE.md), [histórico de métricas](INSIGHTS.md) e [servidor privado e backup](DEPLOYMENT.md). Para conferir o servidor instalado, abra http://127.0.0.1:8000/api/health e verifique os três indicadores. Antes de trocar de versão, encerre a antiga, faça backup dos dados e preserve as configurações privadas do .env. O instalador cria outra pasta de código e mantém a pasta de dados compartilhada. Revise as tarefas agendadas antes de religar o servidor.

## Como escolher a conta que vai postar

1. No aplicativo instalado, abra **Contas conectadas**. Depois de configurar os provedores conforme [REDES.md](REDES.md), use **Conectar** e depois **Adicionar ou reconectar conta**. Autorize cada perfil e confira a identidade em **Testar conexão**. Reautorizar o mesmo perfil atualiza o vínculo.
2. Em **Criar publicação**, selecione o vídeo e use **Escolha as contas**. Filtre por rede e pesquise nome ou ID. Marque apenas os perfis desejados. A lista de selecionados mantém os perfis das outras redes enquanto você pesquisa. Use **Remover** ou **Limpar destinos** para corrigir a seleção.
3. Escolha a pasta de cada conta do Pinterest e os horários de cada destino. Confira a revisão, a visibilidade e os perfis antes de autorizar. Cada perfil recebe a seleção de vídeos. Para vídeos diferentes por conta, faça programações separadas. Mudar um destino antes de confirmar invalida a prévia. Se já confirmou, cancele o agendamento pendente e programe de novo.
4. O TikTok usa o perfil vinculado como referência. No horário, confira se o TikTok está aberto na conta correta e conclua manualmente. O mesmo vale para destinos assistidos sem vínculo.

[Experimente o seletor no Lovable](https://id-preview--3ddd7fea-6a43-4f49-8172-48bbad82dd75.lovable.app/#create) com exemplos fictícios. A simulação não acessa sua biblioteca, credenciais ou contas reais.

## Inicialização assistida no Windows

O instalador verifica a porta 8000. Se o serviço já responder com os três indicadores ativos, abre o painel existente. Para atualizar, primeiro encerre a versão anterior com Ctrl+C, depois use o instalador novo. A abertura depende da conexão à internet para obter a versão e os pacotes necessários. A operação requer computador ligado e terminal aberto. O instalador não configura execução no login do Windows.

Na pasta `%LOCALAPPDATA%\ZFlowStudio` ficam os seguintes itens.

- `Abrir_ZFlow.bat` volta a abrir a instalação. O instalador também tenta criar um atalho na área de trabalho.
- `diagnostico.json` mostra o último teste de vídeo, configuração e inicialização, sem credenciais. Confira a situação ao vivo em http://127.0.0.1:8000/api/health.
- `Configurar redes.bat` abre um formulário local para os dados de aplicativo dos provedores. Campos vazios preservam os valores existentes. Reinicie o servidor após salvar. Nunca informe senhas pessoais nessa janela.
- `.env` guarda a chave de acesso aos vínculos e as configurações dos provedores. Guarde uma cópia privada separada dos backups. Cada perfil Windows com acesso ao arquivo pode ler seu conteúdo.
- `backups` recebe uma cópia do banco e dos arquivos antes de trocar a revisão, caso o banco já exista. Mantenha espaço livre e proteja esses arquivos. Em caso de erro a atualização deve ser interrompida para revisão.

Na primeira instalação é preciso criar a conta local e guardar o código de recuperação. Para autorizar uma rede, consulte **Contas conectadas**. Cada cartão indica variáveis ausentes, retorno OAuth e portal do provedor. O painel mostra configuração local, sem comprovar a aprovação dos aplicativos. Use **Testar conexão** depois de autorizar. Enquanto não houver permissões, o fluxo assistido continua disponível.

O [editor no navegador](https://id-preview--3ddd7fea-6a43-4f49-8172-48bbad82dd75.lovable.app/static/studio.html) funciona sem o servidor. Para usar os perfis reais, abra o aplicativo instalado em http://127.0.0.1:8000/#accounts.
