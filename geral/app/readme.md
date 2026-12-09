# Banco de dados e execução

Em desenvolvimento, o site usa SQLite automaticamente. O arquivo persistente é
criado em `app/instance/petisko.sqlite3`; as tabelas são inicializadas
automaticamente somente quando esse banco está vazio. Para executar localmente,
entre na pasta `geral` e rode:

```bash
pip install -r requirements.txt
flask --app run db upgrade
python run.py
```

Execute `flask --app run db upgrade` também após instalar atualizações que
incluam migrações. Bancos existentes não são alterados automaticamente ao
iniciar o Flask.

No computador que está executando o servidor, acesse `http://127.0.0.1:5000`.
Para abrir o site em outro computador conectado à mesma rede Wi-Fi/rede local:

1. Descubra o endereço IP local do computador que executa o servidor
   (por exemplo, com `ipconfig` no Windows ou `ip addr` no Linux).
2. No outro computador, acesse `http://IP-DO-SERVIDOR:5000`, substituindo pelo
   endereço encontrado.
3. Se a conexão for bloqueada, permita conexões de entrada na porta TCP 5000
   no firewall do computador que executa o servidor.

O servidor precisa continuar em execução. Essa configuração permite acesso
somente pela rede local; para disponibilizar o site pela internet, publique-o
em um serviço de hospedagem. O processo também usa a porta definida pela
variável de ambiente `PORT` (5000 por padrão). A depuração fica desativada por
padrão; não habilite `FLASK_DEBUG` em um servidor acessível por outras pessoas.
Todos os computadores precisam acessar o mesmo endereço do servidor. Assim, os
cadastros ficam no banco desse servidor; executar o site separadamente em cada
computador cria bancos locais que não se sincronizam. O mapa de pet shops e o
feed de animais perdidos atualizam automaticamente a cada 30 segundos enquanto
a página estiver aberta.

O cadastro público cria somente contas de tutor. O administrador do PETisko
usa o e-mail `petiskosuporte@gmail.com` e uma senha configurada fora do código
na variável `PETISKO_ADMIN_PASSWORD`; essa sessão não cria uma conta no banco
nem fica salva em `localStorage`. Em desenvolvimento, configure a variável em
`geral/.env` e mantenha esse arquivo fora do Git. O cadastro e a manutenção de
pet shops são exclusivos da administração; tutores e visitantes continuam
podendo consultar o mapa. Em "Meus Pets" da conta administrativa, é possível
editar os dados, o status no mapa, o horário e a localização, além de excluir
um pet shop. A foto atual é mantida durante a edição.

O catálogo fixo de estabelecimentos fica em `app/catalogo_estabelecimentos.py`
e é combinado com os registros do banco na API pública do mapa. A administração
pode editar esses locais em "Meus Pets" > "Editar estabelecimentos do código";
as alterações ficam como sobrescritas no banco e não modificam o arquivo fonte.
Os horários do catálogo são demonstrativos e não foram confirmados com os
estabelecimentos.

Ao cadastrar um local pela administração, escolha se ele é um pet shop ou um
veterinário/clínica veterinária. O mapa permite filtrar os estabelecimentos por
categoria; os locais já existentes são classificados como pet shops.

O formulário de suporte envia a mensagem pelo servidor diretamente para
`petiskosuporte@gmail.com`. Para habilitar o envio, copie `geral/.env.example`
para `geral/.env` e preencha `SMTP_PASSWORD` com uma senha de app da conta Gmail:

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=helenajoliess@gmail.com
SMTP_PASSWORD=senha-de-app-do-gmail
SMTP_FROM_EMAIL=helenajoliess@gmail.com
SUPPORT_EMAIL=petiskosuporte@gmail.com
PETISKO_ADMIN_EMAIL=petiskosuporte@gmail.com
PETISKO_ADMIN_PASSWORD=<senha definida somente no servidor>
```

No Gmail, ative a verificação em duas etapas e gere uma senha de app; não use a
senha normal da conta. Mantenha `geral/.env` local e nunca publique essa senha.
Depois de configurá-la, reinicie o servidor. Sem a senha de app, o Gmail recusa
o envio automático e o formulário oferece abrir o aplicativo de e-mail do
visitante como alternativa.

Na página de login, "Esqueceu a senha?" envia um link de recuperação para o
e-mail cadastrado. O token expira em 30 minutos, só pode ser usado uma vez e
fica armazenado no banco somente como hash. Em desenvolvimento, o link usa o
endereço da solicitação. Em produção, configure `PUBLIC_BASE_URL` com a URL
HTTPS pública do site; sem ela, o endpoint não envia links de recuperação.
A recuperação é exclusiva para contas de tutor; a senha administrativa é
definida por `PETISKO_ADMIN_PASSWORD`.

Para produção, configure `DATABASE_URL` nas variáveis de ambiente do provedor
do site e aplique as migrações antes de iniciar o serviço:

```text
DATABASE_URL=mysql+mysqlconnector://usuario:senha@host:3306/petisko
DATABASE_URL=postgresql+psycopg://usuario:senha@host:5432/petisko
```

Use a URL fornecida pelo serviço de banco, incluindo os parâmetros de SSL que
ele exigir. Caracteres especiais em usuário e senha devem estar codificados na
URL. Configurações MySQL legadas com `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`
e `DB_PASSWORD` também são aceitas quando o host não for local.

Depois de configurar o acesso ao banco gerenciado, aplique as migrações:

```bash
flask --app run:app db upgrade
```

Em SQLite local, execute o mesmo comando após atualizações com migrações antes
de usar as funcionalidades alteradas.

## Publicação em produção

Configure estas variáveis no painel da hospedagem; não publique valores
secretos no repositório:

```text
APP_ENV=production
SECRET_KEY=<segredo aleatório com pelo menos 32 caracteres>
JWT_SECRET_KEY=<outro segredo aleatório com pelo menos 32 caracteres>
DATABASE_URL=<URL fornecida pelo banco gerenciado>
CORS_ORIGINS=https://seu-dominio.example
PUBLIC_BASE_URL=https://seu-dominio.example
LAYOUT_EDITOR_ENABLED=false
UPLOAD_FOLDER=<caminho de volume persistente da hospedagem>
SMTP_HOST=<servidor SMTP>
SMTP_PORT=587
SMTP_USERNAME=<conta SMTP>
SMTP_PASSWORD=<senha de app ou credencial SMTP>
SMTP_FROM_EMAIL=<remetente autorizado>
SUPPORT_EMAIL=<endereço que recebe as mensagens>
VAPID_PUBLIC_KEY=<chave pública VAPID codificada>
VAPID_PRIVATE_KEY=<caminho ou chave privada VAPID>
VAPID_SUBJECT=mailto:seu-email-de-contato@example.com
WHATSAPP_ACCESS_TOKEN=<token da Meta>
WHATSAPP_PHONE_NUMBER_ID=<ID do número comercial>
WHATSAPP_TEMPLATE_NAME=petisko_notificacao
WHATSAPP_TEMPLATE_LANGUAGE=pt_BR
WHATSAPP_GRAPH_API_VERSION=v22.0
PETISKO_ADMIN_PASSWORD=<senha administrativa configurada localmente>
PETISKO_ADMIN_EMAIL=petiskosuporte@gmail.com
```

`CORS_ORIGINS` aceita uma lista de origens HTTPS separadas por vírgula. Em
produção, a inicialização falha se os segredos estiverem ausentes ou curtos,
se o banco for SQLite, se as origens não estiverem configuradas ou se o editor
visual estiver habilitado. `UPLOAD_FOLDER` também é obrigatório e deve apontar
para um volume persistente. `PETISKO_ADMIN_PASSWORD` também é obrigatória.
Gere `SECRET_KEY` e `JWT_SECRET_KEY` de forma independente; não reutilize os
valores de desenvolvimento nem publique a senha administrativa.

Instale as dependências e inicie o site com um servidor WSGI, por exemplo:

```bash
pip install -r requirements.txt
gunicorn --bind 0.0.0.0:$PORT run:app
```

O caminho de `UPLOAD_FOLDER` precisa apontar para um volume persistente, pois as
fotos dos pets e pet shops são gravadas em subpastas `pets` e `petshops`.
Configure no provedor o backup do banco e do armazenamento de fotos.

Em "Configurações", os dados pessoais, preferências de canais e senha são
salvos na conta. O e-mail usa SMTP. Para ativar Push, configure `VAPID_PUBLIC_KEY`,
`VAPID_PRIVATE_KEY` e `VAPID_SUBJECT`; Push exige HTTPS (localhost é aceito para
desenvolvimento) e permissão do navegador. Para WhatsApp, configure
`WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`,
`WHATSAPP_TEMPLATE_NAME`, `WHATSAPP_TEMPLATE_LANGUAGE` e
`WHATSAPP_GRAPH_API_VERSION` com os dados da Meta WhatsApp Cloud API.

Para gerar as chaves VAPID localmente, entre em `geral\app\instance` e rode
`vapid --gen --applicationServerKey`. O comando grava a chave privada e a
pública nessa pasta e imprime a chave pública codificada para
`VAPID_PUBLIC_KEY`. Configure `VAPID_PRIVATE_KEY` com o caminho da chave PEM;
`app/instance` já é ignorada pelo Git.

O template do WhatsApp deve estar aprovado pela Meta e conter, no corpo, duas
variáveis na ordem `{{1}}` (título) e `{{2}}` (mensagem). O tutor precisa ativar
o canal e cadastrar um telefone brasileiro válido. Os segredos devem ficar
somente em `geral/.env` ou nas variáveis do ambiente de hospedagem, nunca no Git.

O processamento de confirmações e lembretes roda em segundo plano a cada 15
minutos quando iniciado por `python run.py`; também pode ser acionado
manualmente com `flask --app run processar-notificacoes`. Em produção, configure
SMTP e os canais desejados no ambiente e valide cadastro, login, consultas,
vacinas, notificações e restauração dos backups antes de liberar o site.

Crie uma conta de tutor no formulário de cadastro. Após entrar, os cadastros de
pets ficam disponíveis na página "Meus Pets". Para acessar as funções de
administração, configure `PETISKO_ADMIN_PASSWORD` no ambiente do servidor; a
senha não deve ser escrita em arquivos versionados.

O perfil do pet aceita sexo, cor e microchip; a foto pode ser enviada no
cadastro ou no prontuário, em JPG, PNG ou WEBP, com limite de 5 MB. Ela aparece
na lista "Meus Pets". Ao publicar um alerta de desaparecimento, selecione um
pet cadastrado para reutilizar seus dados e sua foto ou informe um novo pet no
próprio formulário. A foto só fica pública enquanto o alerta estiver com status
"perdido".

No cadastro de pet shop, a busca de CEP preenche o endereço com o ViaCEP e
tenta localizar o endereço completo com o Nominatim/OpenStreetMap. O CEP e o
geocodificador podem apontar apenas para uma posição aproximada: informe o
número e clique no mapa ou arraste o marcador para ajustar a posição exata.
Também é possível enviar uma foto JPG, PNG ou WEBP de até 5 MB no próprio
cadastro; ela será exibida nos detalhes do pet shop no mapa.
Quem já tem um cadastro pode atualizar pelo CEP e corrigir o ponto em "Meus
Pets". O mapa usa tiles vetoriais do OpenFreeMap com MapLibre e exibe a
atribuição requerida a OpenFreeMap, OpenMapTiles e OpenStreetMap.
Na página inicial e no mapa, também é possível buscar por CEP; isso permite
ordenar os estabelecimentos ativos pela proximidade mesmo em computadores sem
GPS. O CEP é consultado no ViaCEP e convertido em localização pelo
OpenStreetMap/Nominatim.

Em "Configurações", é possível alternar entre os modos claro e escuro. A
preferência fica salva no navegador e é aplicada nas páginas do PETisko nesse
dispositivo. Os demais dados e preferências são salvos na conta do tutor.

Para editar visualmente o código em desenvolvimento, inicie o Flask com o
editor local habilitado no PowerShell:

```powershell
$env:LAYOUT_EDITOR_ENABLED = "1"
python run.py
```

Abra `http://127.0.0.1:5000/__dev/layout-editor`. O editor aceita conexões
somente do próprio computador e não aparece quando a variável não está
habilitada. Na prévia, arraste para mover e use as alças azuis ou os campos
"Largura" e "Altura" para redimensionar o elemento selecionado. Se selecionar
uma parte interna do card, use "Selecionar pai" até selecionar o card inteiro.
Os controles permitem ajustar cor do texto, cor de fundo e tamanho da fonte; dê
duplo clique em um texto simples para editá-lo diretamente. Para mudar o fundo
amarelo da página, use "Selecionar fundo da página" antes de escolher a cor. Em
"Salvar no código", os estilos são gravados em
`app/static/css/layout-overrides.css` e os textos são guardados no mesmo arquivo
como dados do projeto. Como esses arquivos fazem parte do projeto, as alterações
passam a valer para todos quando forem publicadas. Para iniciar sem o editor no
mesmo terminal, execute `$env:LAYOUT_EDITOR_ENABLED = "0"`.

O feed de animais perdidos e encontrados pode ser consultado sem login e sem
cadastrar um pet. Para publicar um alerta, entre na conta e escolha se o animal
está perdido ou se foi encontrado. No caso de um animal perdido, escolha um pet
já cadastrado ou informe os dados para cadastrá-lo junto ao alerta; nesse caso,
ele também fica disponível em "Meus Pets". Para um animal encontrado, informe
os dados apenas no anúncio: ele não é cadastrado em "Meus Pets".
O autor de um anúncio pode marcá-lo como resolvido; o anúncio permanece visível
com essa indicação, e o botão deixa de aparecer.
Os anúncios também podem ser compartilhados para fora do PETisko; o link abre
a publicação correspondente.
Na página "Lembretes personalizados", o tutor pode criar, editar e excluir
lembretes gerais ou associados a um pet; a notificação é enviada no horário
escolhido, usando os canais ativados nas configurações.

Na página "Meus Pets", o tutor pode excluir somente os próprios pets. A
exclusão é bloqueada quando há consultas vinculadas, para preservar o
prontuário; sem consultas, alertas, vacinas, acessos e notificações do pet
também são removidos. Somente a administração pode cadastrar, editar e
remover pet shops, e somente a administração ou o responsável pela publicação
pode remover um anúncio de animal perdido. Essas permissões são validadas pela
API, independentemente dos botões apresentados no site.
