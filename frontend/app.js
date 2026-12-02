const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let me=null,page='dashboard',clients=[];
let navigationVersion = 0;
async function api(url,options={}){const r=await fetch(url,{headers:{'Content-Type':'application/json'},credentials:'same-origin',...options});let d=await r.json();if(!r.ok)throw Error(d.error||'Ошибка запроса');return d}
function showError(message){const div=document.createElement('div');div.className='notice';div.textContent=message;$('#content').prepend(div)}
function toast(msg){let x=document.createElement('div');x.id='toast';x.textContent=msg;document.body.appendChild(x);setTimeout(()=>x.remove(),2500)}
async function boot(){try{let d=await api('/api/me');me=d.user;$('#login').classList.add('hidden');$('#app').classList.remove('hidden');$('#identity').textContent=me.username+' · '+(me.role==='admin'?'Администратор':'Менеджер');$('#today').textContent=new Date().toLocaleDateString('ru-RU',{year:'numeric',month:'long',day:'numeric'});navigate('dashboard')}catch(e){$('#login').classList.remove('hidden');$('#app').classList.add('hidden')}}
$('#loginForm').onsubmit=async e=>{e.preventDefault();let d=Object.fromEntries(new FormData(e.target));try{await api('/api/login',{method:'POST',body:JSON.stringify(d)});$('#loginError').textContent='';boot()}catch(err){$('#loginError').textContent=err.message}};
$('#logout').onclick=async()=>{await api('/api/logout',{method:'POST',body:'{}'});boot()};document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>navigate(b.dataset.page));
async function navigate(name){const version=++navigationVersion;page=name;document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===name));$('#pageTitle').textContent=({dashboard:'Обзор',tasks:'Управление задачами',clients:'Клиенты',rates:'Курсы валют'})[name];$('#content').innerHTML='';try{await ({dashboard:renderDashboard,tasks:renderTasks,clients:renderClients,rates:renderRates})[name]()}catch(e){if(version===navigationVersion)showError(e.message)}}
async function renderDashboard(){const version=navigationVersion;let d=await api('/api/dashboard');if(version!==navigationVersion)return;const items=[['new','Новые задачи','☷'],['in_progress','В работе','◷'],['done','Выполнено','✓'],['clients','Клиенты','♙']];$('#content').innerHTML='<div class="grid">'+items.map(([k,t,i])=>`<div class="stat"><div class="symbol">${i}</div><div class="value">${d.stats[k]}</div><div class="label">${t}</div></div>`).join('')+'</div><div class="panel"><h2>Панель управления</h2><p class="muted">Отслеживайте задачи, ведите базу клиентов и используйте данные внешнего API для оценки валютных расходов компании.</p><button class="primary" id="goTasks">Перейти к задачам →</button></div>';$('#goTasks').onclick=()=>navigate('tasks')}
const statusText={new:'Новая',in_progress:'В работе',done:'Готово'};
async function renderTasks() {
    const target = $('#content');
    const version = navigationVersion;
    const clientData = await api('/api/clients');
    if (version !== navigationVersion) return;
    clients = clientData.items;
    $('#content').innerHTML=`<div class="toolbar"><div><input class="field" id="q" placeholder="Поиск по задачам"><select id="status"><option value="">Все статусы</option><option value="new">Новые</option><option value="in_progress">В работе</option><option value="done">Готово</option></select></div><button class="primary" id="addTask">+ Новая задача</button></div><div class="panel"><h2>Список задач</h2><div class="table-wrap"><table><thead><tr><th>Название</th><th>Клиент</th><th>Приоритет</th><th>Статус</th><th>Действие</th></tr></thead><tbody id="taskRows"></tbody></table></div><div class="toolbar" id="taskPages"><button class="mini" id="previousPage" disabled>Назад</button><span id="currentPage"></span><button class="mini" id="nextPage" disabled>Далее</button></div></div><div id="taskForm"></div>`;

    let current = 1;
    let requestVersion = 0;
    async function draw() {
        const requested = ++requestVersion;
        const params = new URLSearchParams({q: $('#q').value, status: $('#status').value, page: current});
        const data = await api('/api/tasks?' + params);
        if (version !== navigationVersion || requested !== requestVersion) return;
        const tasks = data.items;
        $('#taskRows').innerHTML = tasks.map(t=>`<tr><td><strong>${esc(t.title)}</strong><div class="muted">${esc(t.description)}</div></td><td>${esc(t.client_name||'—')}</td><td>${({low:'Низкий',medium:'Средний',high:'Высокий'})[t.priority]}</td><td><span class="tag ${t.status}">${statusText[t.status]}</span></td><td><button class="mini" data-edit="${t.id}">Изменить</button> ${me.role==='admin'?`<button class="mini" data-remove="${t.id}">Удалить</button>`:''}</td></tr>`).join('')||'<tr><td colspan="5" class="muted">Ничего не найдено</td></tr>';
        $('#currentPage').textContent = 'Страница ' + data.page;
        $('#previousPage').disabled = data.page === 1;
        $('#nextPage').disabled = !data.has_next;
        target.querySelectorAll('[data-edit]').forEach(button => {
            button.onclick = () => formTask(tasks.find(task => task.id === Number(button.dataset.edit)));
        });
        target.querySelectorAll('[data-remove]').forEach(button => {
            button.onclick = async () => {
                if (!confirm('Удалить задачу?')) return;
                try {
                    await api('/api/tasks/' + button.dataset.remove, {method: 'DELETE'});
                    if (version !== navigationVersion) return;
                    if (tasks.length === 1 && current > 1) current--;
                    await draw();
                } catch (error) {
                    if (version === navigationVersion) showError(error.message);
                }
            };
        });
    }
    function refresh() {
        draw().catch(error => {
            if (version === navigationVersion) showError(error.message);
        });
    }
    $('#previousPage').onclick = () => { current--; refresh(); };
    $('#nextPage').onclick = () => { current++; refresh(); };
    $('#q').oninput = $('#status').onchange = () => { current = 1; refresh(); };
    $('#addTask').onclick = () => formTask();
    await draw();
}
function formTask(task){$('#taskForm').innerHTML=`<div class="panel"><h2>${task?'Редактировать':'Создать'} задачу</h2><form id="taskEditor" class="form-grid"><label>Название<input class="field" name="title" maxlength="200" required value="${esc(task?.title||'')}"></label><label>Клиент<select name="client_id"><option value="">Без клиента</option>${clients.map(c=>`<option value="${c.id}" ${task?.client_id===c.id?'selected':''}>${esc(c.name)}</option>`).join('')}</select></label><label>Статус<select name="status">${Object.keys(statusText).map(x=>`<option value="${x}" ${task?.status===x?'selected':''}>${statusText[x]}</option>`).join('')}</select></label><label>Приоритет<select name="priority">${[['low','Низкий'],['medium','Средний'],['high','Высокий']].map(([k,v])=>`<option value="${k}" ${task?.priority===k?'selected':''}>${v}</option>`).join('')}</select></label><label class="wide">Описание<input class="field" name="description" maxlength="1000" value="${esc(task?.description||'')}"></label><div class="form-actions wide"><button class="primary">Сохранить</button></div></form></div>`;$('#taskEditor').onsubmit=async e=>{e.preventDefault();let d=Object.fromEntries(new FormData(e.target));d.client_id=d.client_id?Number(d.client_id):null;try{await api(task?'/api/tasks/'+task.id:'/api/tasks',{method:task?'PATCH':'POST',body:JSON.stringify(d)});toast('Сохранено');navigate('tasks')}catch(e){showError(e.message)}};$('#taskForm').scrollIntoView({behavior:'smooth'})}
async function renderClients(){const version=navigationVersion;const data=await api('/api/clients');if(version!==navigationVersion)return;clients=data.items;$('#content').innerHTML=`<div class="toolbar"><span class="muted">Контакты клиентов компании</span><button class="primary" id="addClient">+ Добавить клиента</button></div><div class="panel"><h2>Справочник клиентов</h2><div class="table-wrap"><table><thead><tr><th>Клиент</th><th>Эл. почта</th><th>Телефон</th><th></th></tr></thead><tbody>${clients.map(c=>`<tr><td>${esc(c.name)}</td><td>${esc(c.email)}</td><td>${esc(c.phone)}</td><td>${me.role==='admin'?`<button class="mini" data-delclient="${c.id}">Удалить</button>`:''}</td></tr>`).join('')}</tbody></table></div></div><div id="clientForm"></div>`;$('#addClient').onclick=()=>{$('#clientForm').innerHTML='<div class="panel"><h2>Новый клиент</h2><form id="clientEditor" class="form-grid"><label>Наименование<input class="field" name="name" required maxlength="200"></label><label>Эл. почта<input class="field" name="email" type="email"></label><label>Телефон<input class="field" name="phone"></label><div class="form-actions wide"><button class="primary">Сохранить</button></div></form></div>';$('#clientEditor').onsubmit=async e=>{e.preventDefault();try{await api('/api/clients',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});toast('Клиент добавлен');navigate('clients')}catch(e){showError(e.message)}}};document.querySelectorAll('[data-delclient]').forEach(x=>x.onclick=async()=>{if(confirm('Удалить клиента?')){try{await api('/api/clients/'+x.dataset.delclient,{method:'DELETE'});navigate('clients')}catch(e){showError(e.message)}}})}
async function renderRates(){const version=navigationVersion;$('#content').innerHTML='<div class="panel"><h2>Интеграция со сторонним API</h2><p class="muted">Курсы валют Банка России для планирования расходов и расчётов с поставщиками. Обновляются при загрузке страницы.</p><div id="rates" class="grid"></div><button class="primary" id="refresh">Обновить</button></div>';async function load(){try{let d=await api('/api/exchange-rates');if(version!==navigationVersion)return;$('#rates').innerHTML=Object.entries(d.rates).map(([k,v])=>`<div class="stat"><div class="label">${k} / RUB</div><div class="rate">${esc(v)} ₽</div></div>`).join('')+'<p class="muted">Дата курса: '+esc(d.date?.slice(0,10))+'. '+esc(d.source)+'</p>';toast('Данные API обновлены')}catch(e){if(version!==navigationVersion)return;$('#rates').innerHTML='<p class="notice">'+esc(e.message)+'</p>'}}$('#refresh').onclick=load;await load()}
boot();
