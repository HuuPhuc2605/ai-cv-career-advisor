import assert from 'node:assert/strict';
import { test } from 'node:test';
import { applicationRoleLabel, applicationSentences, hasLegacySourceLine, hasNewUses, isRepoUses, meaningfulDescription, parseRepoEvidence, repoUseLines, resourceLabel, resourceSentence, usesHeading } from './repoUses.ts';

const uses={id:'repo-uses-8',content:'• FastAPI: dùng cho các API — app/routes/orders.py\n• Redis: được sử dụng trong dự án — requirements.txt'};

test('generated technology bullets are read for the matching repository only',()=>{
  assert.deepEqual(repoUseLines(8,[uses]),['• FastAPI: dùng cho các API — app/routes/orders.py','• Redis: được sử dụng trong dự án — requirements.txt']);
  assert.deepEqual(repoUseLines(3,[uses]),[]);
});

test('bullets already saved in the project section are carried when no generated section exists',()=>{
  const saved={id:'repo-project-8',content:'org/shop\nShop API\nKinh nghiệm công nghệ:\n• FastAPI: dùng cho các API — app/routes/orders.py\nNguồn: README.md'};
  assert.deepEqual(repoUseLines(8,[],saved),['• FastAPI: dùng cho các API — app/routes/orders.py']);
});

test('a saved project section is replaced only when new bullets are missing from it',()=>{
  const stale={id:'repo-project-8',content:'org/shop\nShop API'};
  const merged={id:'repo-project-8',content:`org/shop\nShop API\n${usesHeading('vi')}\n${uses.content}`};
  assert.equal(hasNewUses(8,[uses],stale),true);
  assert.equal(hasNewUses(8,[uses],merged),false);
  assert.equal(hasNewUses(8,[],stale),false);
});

test('generated sections are recognised and the heading is localised',()=>{
  assert.equal(isRepoUses(uses),true);
  assert.equal(isRepoUses({id:'repo-project-8'}),false);
  assert.equal(usesHeading('en'),'Technology experience:');
});

test('repository evidence links point at the pinned commit and drop unsafe entries',()=>{
  const sha='a'.repeat(40);
  const [repo]=parseRepoEvidence([{repositoryId:8,name:'org/tour-api',sha,
    resources:{httpRoutes:true,items:[{name:'tour',evidence:[{kind:'route',path:'src/Tour Controller.java',route:'/api/tours'}]},
      {name:'Bad Name',evidence:[{path:'x.java'}]},{name:'booking',evidence:[{path:'../etc/passwd'}]}]},
    findings:[{skill:'spring',locations:[{path:'src/TourController.java'}]},{skill:'redis',path:'pom.xml'}]},
    {repositoryId:9,name:'not a repo',sha}]);
  assert.deepEqual(repo.resources,[{name:'tour',evidence:[{path:'src/Tour Controller.java',route:'/api/tours',
    url:`https://github.com/org/tour-api/blob/${sha}/src/Tour%20Controller.java`}]}]);
  assert.deepEqual(repo.usages.map(u=>[u.skill,u.evidence[0].path]),[['spring','src/TourController.java'],['redis','pom.xml']]);
});

const sha='b'.repeat(40);
const labRepo=parseRepoEvidence([{repositoryId:1,name:'Tisjn/KienTrucVaThietKePM',sha,resources:{httpRoutes:true,items:[
  {name:'user',evidence:[{path:'UserController.java'}]},{name:'booking',evidence:[{path:'bookings.controller.ts'}]},
  {name:'call b',evidence:[{path:'ServiceAController.java'}]},{name:'hello',evidence:[{path:'ServiceBController.java'}]},
  {name:'admin',evidence:[{path:'admin/AdminController.java'}]}]},findings:[]}])[0];

test('the functional-area sentence lists only real resources and needs an implemented API framework',()=>{
  assert.deepEqual(labRepo.resources.map(r=>r.name),['user','booking','admin']);
  assert.equal(resourceSentence(labRepo,[{skill:'spring',level:'contribution',role:'mine'},{skill:'express',level:'implementation',role:'mine'}],'vi'),
    'Xây dựng RESTful API cho user, booking và quản trị bằng Spring và Express');
  assert.equal(resourceSentence(labRepo,[{skill:'spring',level:'implementation',role:'partial'}],'en'),
    'Contributed to building RESTful APIs for user, booking and administration with Spring');
  assert.equal(resourceSentence(labRepo,[{skill:'spring',level:'technology',role:'mine'}],'vi'),'');
  assert.equal(resourceSentence({...labRepo,httpRoutes:false},[{skill:'spring',level:'implementation',role:'mine'}],'vi'),
    'Xây dựng các API cho user, booking và quản trị bằng Spring');
  const withAuth={...labRepo,resources:[...labRepo.resources,{name:'auth',evidence:[{path:'AuthController.java',url:'x'}]}]};
  assert.equal(resourceSentence(withAuth,[{skill:'express',level:'implementation',role:'mine'}],'vi'),
    'Xây dựng RESTful API cho user, booking, quản trị và xác thực bằng Express');
  assert.equal(resourceLabel('auth','en'),'authentication');
});

test('a README that only repeats the title is dropped and old source lines are detected',()=>{
  assert.equal(meaningfulDescription('"# KienTrucVaThietKePM"','Tisjn/KienTrucVaThietKePM'),'');
  assert.equal(meaningfulDescription('A web app for booking tours.','org/tour'),'A web app for booking tours.');
  assert.equal(hasLegacySourceLine(`x\nNguồn: README.md · ${sha} · https://github.com/a/b/blob/${sha}/README.md`),true);
  assert.equal(hasLegacySourceLine('x\nGitHub: https://github.com/a/b'),false);
});

test('broker and database areas are parsed with their evidence and become sentences only for implemented skills',()=>{
  const [repo]=parseRepoEvidence([{repositoryId:5,name:'org/shop',sha,resources:{httpRoutes:true,items:[]},findings:[],applications:{
    rabbitmq:{role:'messaging',areas:[{name:'order',evidence:[{kind:'broker',path:'src/OrderConsumer.java',detail:'order.created'}]},
                                      {name:'notification',evidence:[{kind:'file',path:'src/NotificationListener.java'}]},
                                      {name:'Bad Name',evidence:[{path:'x.java'}]}]},
    mysql:{role:'database',areas:[{name:'user',evidence:[{kind:'entity',path:'src/entity/User.java',detail:'User'}]}]},
    redis:{role:'database',areas:[{name:'cart',evidence:[{path:'a.js'}]}]},
    kafka:{role:'messaging',areas:[{name:'stock',evidence:[{path:'../escape.js'}]}]}}}]);
  assert.deepEqual(repo.applications.map(a=>[a.skill,a.areas.map(x=>x.name)]),[['rabbitmq',['order','notification']],['mysql',['user']]]);
  assert.equal(repo.applications[0].areas[0].evidence[0].detail,'order.created');
  const facts=[{skill:'rabbitmq',level:'implementation',role:'mine'},{skill:'mysql',level:'technology',role:'mine'}];
  assert.deepEqual(applicationSentences(repo,facts,'vi'),['Áp dụng RabbitMQ để xử lý bất đồng bộ cho order và notification']);
  assert.deepEqual(applicationSentences(repo,[{skill:'mysql',level:'contribution',role:'partial'}],'en'),
    ['Contributed to designing MySQL data storage for user']);
  assert.deepEqual(parseRepoEvidence([{repositoryId:6,name:'org/old',sha,findings:[]}])[0].applications,[]);
});

test('wave 2: cache, protected and page areas become sentences with their own labels',()=>{
  const [repo]=parseRepoEvidence([{repositoryId:7,name:'org/web',sha,findings:[],applications:{
    redis:{role:'caching',areas:[{name:'product',evidence:[{kind:'cache',path:'src/ProductService.java',detail:'products'}]}]},
    jwt:{role:'authentication',areas:[{name:'order',evidence:[{kind:'route',path:'routes/index.js',route:'/orders'}]},
                                      {name:'admin',evidence:[{kind:'route',path:'routes/index.js',route:'/admin/coupons'}]}]},
    react:{role:'ui',areas:[{name:'tour',evidence:[{kind:'page',path:'src/pages/TourList.tsx'}]}]}}}]);
  assert.deepEqual(repo.applications.map(a=>a.role),['caching','authentication','ui']);
  const facts=[{skill:'redis',level:'implementation',role:'mine'},{skill:'jwt',level:'implementation',role:'mine'},{skill:'react',level:'contribution',role:'partial'}];
  assert.deepEqual(applicationSentences(repo,facts,'vi'),['Sử dụng Redis để lưu đệm dữ liệu cho product',
    'Áp dụng JWT để xác thực truy cập cho order và quản trị','Tham gia xây dựng giao diện React cho tour']);
  assert.equal(applicationRoleLabel('authentication'),'route / chức năng được bảo vệ');
});

test('wave 3: test, container and realtime areas become sentences',()=>{
  const [repo]=parseRepoEvidence([{repositoryId:8,name:'org/platform',sha,findings:[],applications:{
    junit:{role:'testing',areas:[{name:'order',evidence:[{kind:'test',path:'src/test/java/OrderServiceTest.java'}]}]},
    docker:{role:'containerization',areas:[{name:'user',evidence:[{kind:'service',path:'docker-compose.yml',detail:'user-service'}]},
                                           {name:'gateway',evidence:[{kind:'file',path:'gateway/Dockerfile'}]}]},
    socketio:{role:'realtime',areas:[{name:'chat',evidence:[{kind:'event',path:'src/socket.js',detail:'chat:message'}]}]},
    jest:{role:'ui',areas:[{name:'cart',evidence:[{path:'cart.test.js'}]}]}}}]);
  assert.deepEqual(repo.applications.map(a=>a.skill),['junit','docker','socketio']);
  const facts=[{skill:'junit',level:'implementation',role:'mine'},{skill:'docker',level:'implementation',role:'mine'},{skill:'socketio',level:'contribution',role:'partial'}];
  assert.deepEqual(applicationSentences(repo,facts,'vi'),['Viết kiểm thử tự động bằng JUnit cho order',
    'Đóng gói container cho user và gateway bằng Docker','Tham gia áp dụng Socket.IO để cập nhật thời gian thực cho chat']);
  assert.equal(applicationRoleLabel('containerization'),'service / Dockerfile');
});
