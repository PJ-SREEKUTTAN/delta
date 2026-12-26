'use strict';
const $=id=>document.getElementById(id);
const P={plus:'M12 5v14M5 12h14',chat:'M4 5h16v11H10l-5 4v-4H4zM8 10h8',file:'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',dept:'M3 21h18M5 21V9l7-5 7 5v12M10 21v-6h4v6',user:'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21c0-8 16-8 16 0',gear:'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2',out:'M10 4H5v16h5M14 8l4 4-4 4M18 12H9',menu:'M4 6h16M4 12h16M4 18h16',moon:'M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10',expand:'M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7',bell:'M6 17V11a6 6 0 0 1 12 0v6l2 1H4zM10 21h4',clip:'M20 11l-8 8a5 5 0 0 1-7-7l9-9a3 3 0 0 1 5 5l-9 9a1.5 1.5 0 0 1-2-2l8-8',send:'M21 3 3 10l8 3 3 8zM11 13l5-5',stop:'M7 7h10v10H7z',mail:'M3 6h18v12H3zM3 7l9 7 9-7',lock:'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4',eye:'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6',book:'M12 6C9 4 6 4 3 5v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zM12 6v14',cal:'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4M8 14h2M14 14h2',cap:'M2 9l10-5 10 5-10 5zM6 11v5c3 3 9 3 12 0v-5',grid:'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',horn:'M3 10v4h4l9 5V5l-9 5zM19 9v6',upload:'M12 16V4M7 9l5-5 5 5M5 20h14'};
const svg=n=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n]}"/></svg>`;
const DELTA='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2 23.5 22h-6.2L12 12.5 6.7 22H.5z"/></svg>';
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function btn(cls,text,fn,icon){const b=el('button',cls);b.type='button';if(icon)b.innerHTML=svg(icon);if(text)b.append(el('span','grow',text));b.onclick=fn;return b}
const store={get(k){try{return localStorage.getItem(k)||sessionStorage.getItem(k)}catch{return null}},set(k,v,keep=true){try{(keep?localStorage:sessionStorage).setItem(k,v)}catch{}},del(k){try{localStorage.removeItem(k);sessionStorage.removeItem(k)}catch{}}};
let token=store.get('delta.token'),me,chatId=null,view='chat',cat='syllabus',items=[],editing=null,signing=false,abort=null,manage='qa',timer;
function toast(t){$('toast').textContent=t;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,4000)}
async function call(path,method='GET',body,signal){
  const form=body instanceof FormData,headers={Authorization:'Bearer '+(token||'')};if(body&&!form)headers['Content-Type']='application/json';
  const r=await fetch('/api/'+path,{method,headers,signal,body:form?body:body&&JSON.stringify(body)});
  if(!r.ok){let d={};try{d=await r.json()}catch{}if(r.status===401&&me)signOut();throw Error(typeof d.detail==='string'?d.detail:'Something went wrong. Try again.')}
  return r}
const api=async(...a)=>(await call(...a)).json();
const safe=fn=>async(...a)=>{try{await fn(...a)}catch(e){toast(e.message)}};
const safeUrl=u=>/^(https?:\/\/|\/uploads\/)/.test(u)?u:'#';

/* sign in */
function mode(s){signing=s;$('tabSignup').classList.toggle('on',s);$('tabLogin').classList.toggle('on',!s);$('nameField').hidden=!s;$('authForm').elements.name.required=s;$('extras').hidden=s;
  $('authTitle').textContent=s?'Create Account':'Welcome Back';$('authSub').textContent=s?'Sign up to start using DELTA':'Sign in to continue to DELTA';$('go').textContent=s?'Sign Up':'Login';
  $('switchText').textContent=s?'Already have an account?':"Don't have an account?";$('switch').textContent=s?'Login':'Sign up';$('authMsg').textContent=''}
$('tabLogin').onclick=()=>mode(false);$('tabSignup').onclick=()=>mode(true);$('switch').onclick=()=>mode(!signing);
$('eye').onclick=()=>{const p=$('authForm').elements.password;p.type=p.type==='password'?'text':'password'};
$('forgot').onclick=()=>$('authMsg').textContent='Password reset is not set up yet. Contact the college admin.';
$('authForm').onsubmit=async e=>{e.preventDefault();const f=e.target.elements,keep=f.remember.checked,data={email:f.email.value,password:f.password.value};
  try{if(signing)await api('signup','POST',{...data,name:f.name.value});const d=await api('login','POST',{...data,remember:keep});token=d.token;store.set('delta.token',token,keep);e.target.reset();await start()}catch(x){$('authMsg').textContent=x.message}};
function signOut(){store.del('delta.token');token=me=null;chatId=null;$('authForm').reset();mode(false);$('app').hidden=true;$('auth').hidden=false}
const logout=safe(async()=>{abort?.abort();await api('logout','POST').catch(()=>{});signOut()});

/* shell */
const ADMIN=['dashboard','manage','students'];
function sidebar(){
  const admin=ADMIN.includes(view)||(view==='settings'&&$('app').dataset.admin==='1');$('app').dataset.admin=admin?'1':'';
  const s=$('side');s.replaceChildren();const logo=el('div','logo');logo.innerHTML=DELTA+`<div><b>DELTA</b><small>${admin?'Admin Panel':'College Assistant'}</small></div>`;s.append(logo);
  const nav=(label,icon,on,fn,cls='')=>s.append(btn('nav '+cls+(on?' on':''),label,()=>{$('app').classList.remove('open');fn()},icon));
  if(admin){
    nav('Dashboard','grid',view==='dashboard',()=>show('dashboard'));
    for(const [label,icon,c] of [['Knowledge Base','chat','qa'],['Departments','dept','department'],['Timetables','cal','timetable'],['Results','file','result'],['Announcements','horn','announcement']])
      nav(label,icon,view==='manage'&&manage===c,()=>openManage(c,label));
    nav('Student Management','user',view==='students',()=>show('students'));nav('Settings','gear',view==='settings',()=>show('settings'));nav('Back to Chat','chat',false,()=>show('chat'));
    const sp=el('div','account');s.append(sp)
  }else{
    if(view==='chat'||view==='chats')nav('New Chat','plus',false,newChat,'new');
    for(const [v,label,icon] of [['chats','Chats','chat'],['resources','Resources','file'],['departments','Departments','dept'],['profile','Profile','user'],['settings','Settings','gear']])nav(label,icon,view===v,()=>show(v));
    if(me.role==='admin')nav('Admin Panel','grid',false,()=>show('dashboard'));
    if(view==='resources'){const h=btn('help','Need help? Ask DELTA!',()=>show('chat'));s.append(h)}
    const a=el('div','account'),t=el('div');t.append(el('b','',me.name),el('small','',$('dept').value));a.append(el('span','avatar',me.name[0].toUpperCase()),t);s.append(a)}
  nav('Log Out','out',false,logout)}
const show=safe(async v=>{view=v;for(const s of document.querySelectorAll('.view'))s.hidden=s.id!=='v-'+v;sidebar();
  const adm=!!$('app').dataset.admin;$('dept').hidden=v!=='chat';$('search').hidden=v!=='resources';$('theme').hidden=$('full').hidden=v!=='chat';$('bell').hidden=!adm;$('who').hidden=v==='chat';
  if(v==='resources'){items=await api('items');drawCards()}
  if(v==='chats')await drawChats();
  if(v==='departments'){const d=(await api('items')).filter(i=>i.category==='department');$('deptCards').replaceChildren(...d.map(i=>card(i)));if(!d.length)$('deptCards').append(el('p','muted','No departments yet.'))}
  if(v==='profile')$('profile').replaceChildren(el('h3','',me.name),el('div','',me.email),el('div','muted',me.role));
  if(v==='dashboard')await dashboard();
  if(v==='students')await students()});

/* chat */
function markdown(t){const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  return t.split('```').map((part,i)=>i%2?'<pre><code>'+esc(part.replace(/^\w*\n/,''))+'</code></pre>':esc(part).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/`([^`\n]+)`/g,'<code>$1</code>').replace(/^#{1,4} (.+)$/gm,'<b>$1</b>').replace(/^\s*[*-] /gm,'• ').replace(/(https?:\/\/[^\s<]+[^\s<.,)])/g,'<a href="$1" target="_blank" rel="noopener">$1</a>')).join('')}
function bubble(role,text){$('welcome').hidden=true;const m=el('div','msg '+role),body=el('div');if(role==='user')body.textContent=text;else body.innerHTML=markdown(text);m.append(body);$('messages').append(m);return m}
function tools(){document.querySelectorAll('.tools').forEach(t=>t.remove());const all=[...$('messages').querySelectorAll('.model')];
  all.forEach((m,i)=>{const t=el('div','tools');t.append(btn('','Copy',()=>navigator.clipboard.writeText(m.firstChild.innerText).then(()=>toast('Copied'),()=>toast('Could not copy'))));if(i===all.length-1&&m===$('messages').lastChild)t.append(btn('','Regenerate',()=>ask('',true)));m.append(t)})}
function newChat(){abort?.abort();chatId=null;$('messages').replaceChildren();$('welcome').hidden=false;show('chat')}
const openChat=safe(async id=>{abort?.abort();const list=await api('chats/'+id);chatId=id;$('messages').replaceChildren();list.forEach(m=>bubble(m.role,m.text));tools();show('chat')});
function busy(on){$('send').innerHTML=svg(on?'stop':'send');$('send').setAttribute('aria-label',on?'Stop':'Send')}
async function ask(text,regenerate=false){
  if(abort)return;if(!regenerate&&!text.trim())return;
  if(regenerate){const last=$('messages').lastChild;if(last?.classList.contains('model'))last.remove()}else bubble('user',text);
  const out=bubble('model','…'),ctrl=abort=new AbortController();let answer='';busy(true);
  try{const r=await call('chat','POST',{message:text,chat_id:chatId,regenerate,context:$('dept').value},ctrl.signal);if(ctrl===abort)chatId=Number(r.headers.get('X-Chat-Id'))||chatId;
    const reader=r.body.getReader(),dec=new TextDecoder();for(;;){const {done,value}=await reader.read();if(done)break;answer+=dec.decode(value,{stream:true});out.firstChild.innerHTML=markdown(answer);$('scroll').scrollTop=1e9}}
  catch(x){if(x.name!=='AbortError')out.firstChild.textContent=x.message;else if(!answer)out.firstChild.textContent='Stopped.'}
  finally{abort=null;busy(false);tools();$('scroll').scrollTop=1e9}}
$('composer').onsubmit=e=>{e.preventDefault();if(abort)return abort.abort();const t=$('input').value;$('input').value='';grow();ask(t)};
const grow=()=>{const i=$('input');i.style.height='auto';i.style.height=Math.min(i.scrollHeight,140)+'px'};
$('input').oninput=grow;$('input').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&matchMedia('(pointer:fine)').matches){e.preventDefault();if(!abort)$('composer').requestSubmit()}};
$('attach').onclick=()=>toast('File attachments are coming soon.');
async function drawChats(){const list=await api('chats');$('chatList').replaceChildren(...list.map(c=>{const row=el('div','line');row.append(btn('grow',c.title,()=>openChat(c.id)),
  btn('textbtn','Rename',safe(async()=>{const t=prompt('New name',c.title)?.trim();if(t){await api('chats/'+c.id,'PUT',{title:t.slice(0,60)});drawChats()}})),
  btn('textbtn','Delete',safe(async()=>{if(confirm('Delete this chat?')){await api('chats/'+c.id,'DELETE');if(chatId===c.id){chatId=null;$('messages').replaceChildren();$('welcome').hidden=false}drawChats()}})));return row}));
  if(!list.length)$('chatList').append(el('p','muted','No chats yet. Start with New Chat.'))}

/* resources and admin */
function card(i,admin){const c=el('div','card res');c.innerHTML=svg('file');c.append(el('b','',i.title),el('small','',i.source||'College admin'));if(admin&&i.body)c.append(el('span','muted',i.body.slice(0,140)));
  const end=el('div','end');if(i.link){const a=el('a','','View →');a.href=safeUrl(i.link);a.target='_blank';a.rel='noopener';end.append(a)}else if(i.body)end.append(btn('textbtn','Read',()=>toast(i.body)));
  if(admin)end.append(btn('textbtn','Edit',()=>{editing=i.id;for(const k of ['category','title','body','source','link'])$('itemForm').elements[k].value=i[k];$('itemForm').scrollIntoView()}),btn('textbtn','Delete',safe(async()=>{if(confirm('Delete this entry?')){await api('items/'+i.id,'DELETE');openManage(manage)}})));
  c.append(end);return c}
function drawCards(){const q=$('search').value.toLowerCase(),cats=cat==='other'?['other','qa','announcement']:[cat];const found=items.filter(i=>(q?true:cats.includes(i.category))&&(i.title+' '+i.body+' '+i.source).toLowerCase().includes(q));
  $('cards').replaceChildren(...found.map(i=>card(i)));if(!found.length)$('cards').append(el('p','muted','Nothing here yet.'))}
$('search').oninput=drawCards;
$('cats').replaceChildren(...[['syllabus','Syllabus'],['notes','Study Notes'],['timetable','Timetables'],['result','Results'],['other','Others']].map(([k,l])=>{const b=btn(k===cat?'on':'',l,()=>{cat=k;for(const x of $('cats').children)x.classList.toggle('on',x===b);drawCards()});return b}));
let manageName='Knowledge Base';
const openManage=safe(async(c,label)=>{manage=c;if(label)manageName=label;await show('manage');$('manageTitle').textContent=manageName;clearForm();items=await api('items');
  const list=items.filter(i=>c==='qa'?!['timetable','result','announcement','department'].includes(i.category):i.category===c);$('manageList').replaceChildren(...list.map(i=>card(i,true)));if(!list.length)$('manageList').append(el('p','muted','No entries yet.'))});
function clearForm(){editing=null;$('itemForm').reset();$('itemForm').elements.category.value=manage}
$('cancel').onclick=clearForm;
$('file').onchange=safe(async e=>{if(!e.target.files[0])return;const f=new FormData();f.append('file',e.target.files[0]);const d=await api('upload','POST',f);$('itemForm').elements.link.value=d.link;toast('Uploaded. Press Save to publish it.')});
$('itemForm').onsubmit=safe(async e=>{e.preventDefault();const data={};for(const k of ['category','title','body','source','link'])data[k]=e.target.elements[k].value;await api('items'+(editing?'/'+editing:''),editing?'PUT':'POST',data);toast('Saved');openManage(manage)});
async function dashboard(){const d=await api('admin/dashboard');
  $('stats').replaceChildren(...[[d.chats,'Total Chats','chat'],[d.students,'Registered Students','user'],[d.resources,'Resources','file']].map(([n,l,i])=>{const c=el('div','card stat'),ic=el('span'),t=el('div');ic.innerHTML=svg(i);t.append(el('b','',n),el('small','muted',l));c.append(ic,t);return c}));
  $('activity').replaceChildren(...d.activity.map(a=>{const r=el('div','line'),t=el('div','grow',a.text);t.append(el('small','',new Date(a.created*1000).toLocaleString()));r.append(t);return r}));if(!d.activity.length)$('activity').append(el('p','muted','No activity yet.'))}
$('actions').replaceChildren(...[['Add Question & Answer','plus','qa','Knowledge Base'],['Upload Document','upload','other','Knowledge Base'],['Update Timetable','cal','timetable','Timetables'],['Post Announcement','horn','announcement','Announcements']].map(([l,i,c,name])=>btn('line',l,async()=>{await openManage(c==='other'?'qa':c,name);$('itemForm').elements.category.value=c},i)));
async function students(){const list=await api('admin/students');$('studentList').replaceChildren(...list.map(s=>{const r=el('div','line'),t=el('div','grow',s.name);t.append(el('small','',s.email));r.append(t,btn('textbtn','Remove',safe(async()=>{if(confirm(`Remove ${s.name} and their chats?`)){await api('admin/students/'+s.id,'DELETE');students()}})));return r}));if(!list.length)$('studentList').append(el('p','muted','No students yet.'))}

/* top bar and start */
function theme(t){t=t||(document.documentElement.dataset.theme==='dark'?'light':'dark');document.documentElement.dataset.theme=t;store.set('delta.theme',t)}
$('theme').onclick=$('theme2').onclick=()=>theme();theme(store.get('delta.theme')||'light');
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.();
$('menu').onclick=()=>$('app').classList.toggle(matchMedia('(max-width:760px)').matches?'open':'closed');
$('scrim').onclick=()=>$('app').classList.remove('open');
$('who').onclick=()=>show('profile');
$('bell').onclick=safe(async()=>{const a=(await api('items')).filter(i=>i.category==='announcement').slice(0,3);toast(a.length?a.map(i=>i.title).join('\n'):'No announcements.')});
for(const s of [6,5,4,3,2,1])for(const b of ['Computer','Electronics','Electrical','Mechanical','Civil'])$('dept').append(el('option','',`S${s} ${b} Engineering`));
$('dept').value=store.get('delta.dept')||'S6 Computer Engineering';$('dept').onchange=()=>{store.set('delta.dept',$('dept').value);sidebar()};
$('quick').replaceChildren(...[['Syllabus','book'],['Exam Timetable','cal'],['Admission','cap'],['Results','file']].map(([l,i])=>btn('',l,()=>ask(l),i)));
document.querySelectorAll('[data-i]').forEach(e=>e.innerHTML=svg(e.dataset.i));
document.querySelector('.hero .logo').innerHTML=DELTA+'<div><b>DELTA</b><small>College Assistant</small></div>';document.querySelector('.mark').innerHTML=DELTA;
async function start(){if(!token)return signOut();try{me=await api('me')}catch{return signOut()}
  $('auth').hidden=true;$('app').hidden=false;$('who').textContent=me.name[0].toUpperCase();$('messages').replaceChildren();$('welcome').hidden=false;$('app').dataset.admin='';show(me.role==='admin'?'dashboard':'chat')}
start();
