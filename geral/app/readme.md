# Banco de dados e execução

Em desenvolvimento, o site usa SQLite automaticamente. O arquivo persistente é
criado em `app/instance/petisko.sqlite3` e as tabelas são inicializadas ao
iniciar o Flask. Para executar localmente, entre na pasta `geral` e rode:

```bash
pip install -r requirements.txt
flask --app run db upgrade
python run.py
```

Execute `flask --app run db upgrade` também após instalar atualizações que
incluam migrações. A inicialização automática cria tabelas ausentes, mas não
atualiza a estrutura de tabelas existentes.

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

Contas dos tipos tutor e pet shop podem usar o mesmo login para cadastrar pets
e um estabelecimento.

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
```

No Gmail, ative a verificação em duas etapas e gere uma senha de app; não use a
senha normal da conta. Mantenha `geral/.env` local e nunca publique essa senha.
Depois de configurá-la, reinicie o servidor. Sem a senha de app, o Gmail recusa
o envio automático e o formulário oferece abrir o aplicativo de e-mail do
visitante como alternativa.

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
flask --app run db upgrade
```

Em SQLite local, execute o mesmo comando após atualizações com migrações antes
de usar as funcionalidades alteradas.

Crie uma conta no formulário de cadastro e selecione o perfil de tutor ou pet
shop. Após entrar, os cadastros correspondentes ficam
disponíveis na página "Meus Pets".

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
dispositivo.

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

O feed de animais perdidos pode ser consultado sem login e sem cadastrar um
pet. Para publicar um alerta, entre na conta e escolha um pet já cadastrado ou
informe os dados do animal diretamente no formulário. Nesse segundo caso, o pet
e o alerta são cadastrados juntos e o pet também fica disponível em "Meus Pets".

Na página "Meus Pets", o tutor pode excluir somente os próprios pets. A
exclusão é bloqueada quando há consultas vinculadas, para preservar o
prontuário; sem consultas, alertas, vacinas, acessos e notificações do pet
também são removidos. A conta de pet shop pode excluir somente o próprio
estabelecimento. Essas permissões são
validadas pela API, independentemente dos botões apresentados no site.
