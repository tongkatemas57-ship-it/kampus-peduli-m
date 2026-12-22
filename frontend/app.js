"use strict";
const $ = id => document.getElementById(id);
const money = n => new Intl.NumberFormat("id-ID", {style:"currency",currency:"IDR",maximumFractionDigits:0}).format(n);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const dateText = v => new Date(v + "T00:00:00").toLocaleDateString("id-ID",{day:"2-digit",month:"short",year:"numeric"});
let state = {view:"dashboard", summary:null, donations:[], expenses:[], edit:null, delete:null};
const info = {
 dashboard:["Ringkasan kas","Pantau donasi, penyaluran, dan saldo bantuan secara transparan.","Riwayat transaksi","Catatan donasi dan bantuan terbaru."],
 donations:["Donasi masuk","Kelola pencatatan donasi mahasiswa dan masyarakat.","Daftar donasi","Semua dana yang masuk berdasarkan pos bantuan."],
 expenses:["Pengeluaran bantuan","Catat penyaluran dana dengan kontrol saldo setiap pos.","Daftar pengeluaran","Alokasi kas untuk kegiatan sosial dan bantuan."]
};
async function api(path, options={}) {
 const response = await fetch(path, {cache:"no-store",...options,headers:{"Content-Type":"application/json",...(options.headers || {})}});
 let data; try {data = await response.json()} catch {throw new Error("Respons layanan tidak valid (HTTP "+response.status+").")}
 const id = response.headers.get("X-Handled-By") || data.served_by_container_id;
 if(id) $("replica").textContent=id;
 if(!response.ok) throw new Error(data.error || "Permintaan gagal.");
 return data;
}
function showMessage(msg,error=false) {
 $("alert").textContent=msg; $("alert").hidden=!msg;
 $("alert").classList.toggle("error",error);
}
async function reload() {
 $("refresh").disabled=true;
 try {
   const [summary,donations,expenses] = await Promise.all([api("/summary"),api("/donations"),api("/expenses")]);
   state.summary=summary; state.donations=donations.items; state.expenses=expenses.items;
   $("health-dot").className="dot online";$("health-text").textContent="Backend aktif";
   render();
 } catch(e) {
   $("health-dot").className="dot offline";$("health-text").textContent="Layanan terganggu";showMessage(e.message,true);
 } finally {$("refresh").disabled=false;}
}
function render() {
 const s=state.summary;if(!s)return;
 $("donated").textContent=money(s.donated);$("spent").textContent=money(s.spent);$("balance").textContent=money(s.balance);
 $("donation-count").textContent=state.donations.length+" transaksi masuk";
 $("expense-count").textContent=state.expenses.length+" transaksi keluar";
 $("funds").innerHTML=s.funds.map(f=>{
   const pct=f.donated ? Math.min(100, Math.round(100*f.spent/f.donated)) : 0;
   return '<article class="fund-card"><h3>'+esc(f.name)+'</h3><strong>'+money(f.balance)+'</strong><div class="progress" role="progressbar" aria-label="Dana tersalurkan" aria-valuenow="'+pct+'" aria-valuemin="0" aria-valuemax="100"><span style="width:'+pct+'%"></span></div><div class="fund-meta"><span>'+pct+'% tersalurkan</span><span>dari '+money(f.donated)+'</span></div></article>';
 }).join("");
 const current=$("fund-filter").value;
 $("fund-filter").innerHTML='<option value="">Semua pos</option>'+s.funds.map(f=>'<option value="'+f.id+'">'+esc(f.name)+'</option>').join("");
 $("fund-filter").value=current;
 renderRows();
}
function renderRows() {
 const types=state.view==="dashboard"?["donations","expenses"]:[state.view];
 const q=$("search").value.toLowerCase().trim(), fund=$("fund-filter").value;
 const all=types.flatMap(type=>state[type].map(item=>({...item,type}))).sort((a,b)=>b.date.localeCompare(a.date)||b.created_at.localeCompare(a.created_at));
 const matching=all.filter(r=>(!fund || r.fund_id===Number(fund)) && (!q || [r.donor,r.purpose,r.note,r.fund_name,r.date,r.amount].join(" ").toLowerCase().includes(q)));
 $("rows").innerHTML=matching.length?matching.map(r=>{
   const inc=r.type==="donations", label=inc?r.donor:r.purpose;
   return '<tr><td>'+esc(dateText(r.date))+'</td><td><strong>'+esc(label)+'</strong>'+(r.note?'<small>'+esc(r.note)+'</small>':"")+'</td><td>'+esc(r.fund_name)+'</td><td><span class="status '+(inc?"in":"out")+'">'+(inc?"Donasi":"Pengeluaran")+'</span></td><td class="amount-cell '+(inc?"amount-in":"amount-out")+'">'+(inc?"+":"−")+money(r.amount)+'</td><td class="action-cell"><button class="action-btn" data-edit="'+r.type+':'+r.id+'">Edit</button><button class="action-btn remove" data-delete="'+r.type+':'+r.id+'">Hapus</button></td></tr>';
 }).join(""):'<tr><td colspan="6" class="empty">'+(all.length?"Tidak ada transaksi sesuai pencarian.":"Belum ada transaksi. Tambahkan donasi untuk memulai.")+'</td></tr>';
 $("table-footer").textContent="Menampilkan "+matching.length+" dari "+all.length+" transaksi";
}
function switchView(view) {
 state.view=view;
 const [title,desc,tt,sub]=info[view];
 $("page-title").textContent=title;$("page-description").textContent=desc;$("table-title").textContent=tt;$("table-subtitle").textContent=sub;
 $("funds-section").hidden=view!=="dashboard";
 document.querySelectorAll(".nav-item").forEach(x=>{x.classList.toggle("active",x.dataset.view===view);if(x.dataset.view===view)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current");});
 $("search").value="";$("fund-filter").value="";
 $("add-transaction").textContent=view==="expenses"?"＋ Pengeluaran":"＋ Donasi";
 renderRows();
}
function updateFundBalance() {
 const f=state.summary?.funds.find(f=>f.id===Number($("fund").value));
 $("fund-balance").textContent=f?"Saldo posisi saat ini: "+money(f.balance):"";
}
function openEditor(type,item=null) {
 if(!state.summary){showMessage("Tunggu backend siap.",true);return}
 state.edit={type,id:item?.id};
 const inc=type==="donations";
 $("dialog-title").textContent=(item?"Edit ":"Tambah ")+(inc?"donasi":"pengeluaran");
 $("dialog-info").textContent=inc?"Catat dana masuk pada pos bantuan.":"Pengeluaran hanya dapat dilakukan jika saldo pos mencukupi.";
 $("name-label").textContent=inc?"Nama donatur":"Tujuan pengeluaran";
 $("name").placeholder=inc?"Contoh: Donatur anonim":"Contoh: Paket sembako";
 $("fund").innerHTML=state.summary.funds.map(f=>'<option value="'+f.id+'">'+esc(f.name)+'</option>').join("");
 $("name").value=item?.[inc?"donor":"purpose"]||"";
 $("amount").value=item?.amount??"";
 const now=new Date();$("date").value=item?.date||new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,10);
 $("fund").value=item?.fund_id||state.summary.funds[0].id;
 $("note").value=item?.note||"";
 $("form-error").hidden=true; updateFundBalance();$("editor").showModal();$("name").focus();
}
$("transaction-form").addEventListener("submit",async e=>{
 e.preventDefault(); const ctx=state.edit;if(!ctx)return;
 const data={fund_id:Number($("fund").value),amount:Number($("amount").value),date:$("date").value,note:$("note").value};
 data[ctx.type==="donations"?"donor":"purpose"]=$("name").value;
 $("save").disabled=true;$("form-error").hidden=true;
 try {
  await api("/"+ctx.type+(ctx.id?"/"+ctx.id:""),{method:ctx.id?"PUT":"POST",body:JSON.stringify(data)});
  $("editor").close();showMessage("Transaksi berhasil "+(ctx.id?"diperbarui.":"dicatat."));await reload();
 }catch(err){$("form-error").textContent=err.message;$("form-error").hidden=false}finally{$("save").disabled=false}
});
function openDelete(type,item){
 state.delete={type,id:item.id};
 $("delete-message").textContent="Hapus "+(item.donor||item.purpose)+" senilai "+money(item.amount)+"? Saldo akan dihitung ulang.";
 $("delete-error").hidden=true;$("confirmation").showModal();
}
$("delete-button").addEventListener("click",async()=>{
 $("delete-button").disabled=true;
 try{await api("/"+state.delete.type+"/"+state.delete.id,{method:"DELETE"});$("confirmation").close();showMessage("Transaksi berhasil dihapus.");await reload()}
 catch(e){$("delete-error").textContent=e.message;$("delete-error").hidden=false}finally{$("delete-button").disabled=false}
});
document.addEventListener("click",e=>{
 const el=e.target.closest("button");if(!el)return;
 if(el.dataset.view)switchView(el.dataset.view);
 if(el.dataset.create)openEditor(el.dataset.create);
 const action=el.dataset.edit||el.dataset.delete;
 if(action){const [type,id]=action.split(":");const item=state[type].find(r=>r.id===Number(id));if(item)el.dataset.edit?openEditor(type,item):openDelete(type,item)}
});
$("add-transaction").onclick=()=>openEditor(state.view==="expenses"?"expenses":"donations");
$("refresh").onclick=()=>{showMessage("");reload()};
$("search").oninput=renderRows;$("fund-filter").onchange=renderRows;$("fund").onchange=updateFundBalance;
$("close-dialog").onclick=$("cancel").onclick=()=>$("editor").close();
$("close-confirm").onclick=$("cancel-delete").onclick=()=>$("confirmation").close();
reload();
