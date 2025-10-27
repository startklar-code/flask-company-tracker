// ===================== التنقل بين الأقسام =====================
const sections = {
  purchases: document.getElementById("section-purchases"),
  faults: document.getElementById("section-faults"),
  usages: document.getElementById("section-usages")
};
const buttons = {
  purchases: document.getElementById("btn-purchases"),
  faults: document.getElementById("btn-faults"),
  usages: document.getElementById("btn-usages")
};
function showSection(name){
  for(let key in sections){
    sections[key].classList.add("d-none");
    buttons[key].classList.remove("active");
  }
  sections[name].classList.remove("d-none");
  buttons[name].classList.add("active");
}
buttons.purchases.onclick=()=>showSection("purchases");
buttons.faults.onclick=()=>showSection("faults");
buttons.usages.onclick=()=>showSection("usages");

// ===================== المشتريات =====================
async function loadPurchases() {
  const res = await fetch("/api/purchases");
  const data = await res.json();
  const tbody = document.getElementById("purchase-table");
  tbody.innerHTML = data.map(p => `
    <tr>
      <td>${p.name}</td>
      <td>${p.type}</td>
      <td>${p.code}</td>
      <td>${p.count}</td>
      <td>${p.price}</td>
      <td>${p.date}</td>
      <td>${p.notes}</td>
      <td class="d-flex justify-content-end">
        <button class="btn btn-warning btn-sm me-1" onclick="editPurchase(${p.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-danger btn-sm" onclick="deletePurchase(${p.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join("");
}
loadPurchases();

async function submitPurchase(e){
  e.preventDefault();
  const form = document.getElementById("purchase-form");
  const data = {
    name: form.p_name.value,
    type: form.p_type.value,
    code: form.p_code.value,
    count: parseInt(form.p_count.value),
    price: parseFloat(form.p_price.value),
    date: form.p_date.value,
    notes: form.p_notes.value
  };
  const id = form.dataset.editId;
  if(id){ // تعديل
    await fetch(`/api/purchases/${id}`, { method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
    delete form.dataset.editId;
  } else { // إضافة
    await fetch("/api/purchases", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
  }
  form.reset();
  loadPurchases();
}
document.getElementById("purchase-form").addEventListener("submit", submitPurchase);

window.editPurchase = async function(id){
  const res = await fetch("/api/purchases");
  const data = await res.json();
  const p = data.find(x=>x.id===id);
  const form = document.getElementById("purchase-form");
  form.p_name.value = p.name;
  form.p_type.value = p.type;
  form.p_code.value = p.code;
  form.p_count.value = p.count;
  form.p_price.value = p.price;
  form.p_date.value = p.date;
  form.p_notes.value = p.notes;
  form.dataset.editId = id;
}

window.deletePurchase = async function(id){
  if(confirm("هل أنت متأكد من حذف هذا العنصر؟")){
    await fetch(`/api/purchases/${id}`, {method:"DELETE"});
    loadPurchases();
  }
}

// ===================== الأعطال =====================
async function loadFaults() {
  const res = await fetch("/api/faults");
  const data = await res.json();
  const tbody = document.getElementById("fault-table");
  tbody.innerHTML = data.map(f => `
    <tr>
      <td>${f.name}</td>
      <td>${f.type}</td>
      <td>${f.code}</td>
      <td>${f.count}</td>
      <td>${f.date}</td>
      <td>${f.notes}</td>
      <td class="d-flex justify-content-end">
        <button class="btn btn-warning btn-sm me-1" onclick="editFault(${f.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-danger btn-sm" onclick="deleteFault(${f.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join("");
}
loadFaults();

async function submitFault(e){
  e.preventDefault();
  const form = document.getElementById("fault-form");
  const data = {
    name: form.f_name.value,
    type: form.f_type.value,
    code: form.f_code.value,
    count: parseInt(form.f_count.value),
    date: form.f_date.value,
    notes: form.f_notes.value
  };
  const id = form.dataset.editId;
  if(id){
    await fetch(`/api/faults/${id}`, { method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
    delete form.dataset.editId;
  } else {
    await fetch("/api/faults", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
  }
  form.reset();
  loadFaults();
}
document.getElementById("fault-form").addEventListener("submit", submitFault);

window.editFault = async function(id){
  const res = await fetch("/api/faults");
  const data = await res.json();
  const f = data.find(x=>x.id===id);
  const form = document.getElementById("fault-form");
  form.f_name.value = f.name;
  form.f_type.value = f.type;
  form.f_code.value = f.code;
  form.f_count.value = f.count;
  form.f_date.value = f.date;
  form.f_notes.value = f.notes;
  form.dataset.editId = id;
}

window.deleteFault = async function(id){
  if(confirm("هل أنت متأكد من حذف هذا العنصر؟")){
    await fetch(`/api/faults/${id}`, {method:"DELETE"});
    loadFaults();
  }
}

// ===================== الاستعمال =====================
async function loadUsages() {
  const res = await fetch("/api/usages");
  const data = await res.json();
  const tbody = document.getElementById("usage-table");
  tbody.innerHTML = data.map(u => `
    <tr>
      <td>${u.worker}</td>
      <td>${u.name}</td>
      <td>${u.type}</td>
      <td>${u.count}</td>
      <td>${u.date}</td>
      <td>${u.status}</td>
      <td>${u.notes}</td>
      <td class="d-flex justify-content-end">
        <button class="btn btn-warning btn-sm me-1" onclick="editUsage(${u.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-danger btn-sm" onclick="deleteUsage(${u.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join("");
}
loadUsages();

async function submitUsage(e){
  e.preventDefault();
  const form = document.getElementById("usage-form");
  const data = {
    worker: form.u_worker.value,
    name: form.u_name.value,
    type: form.u_type.value,
    count: parseInt(form.u_count.value),
    date: form.u_date.value,
    status: form.u_status.value,
    notes: form.u_notes.value
  };
  const id = form.dataset.editId;
  if(id){
    await fetch(`/api/usages/${id}`, { method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
    delete form.dataset.editId;
  } else {
    await fetch("/api/usages", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data) });
  }
  form.reset();
  loadUsages();
}
document.getElementById("usage-form").addEventListener("submit", submitUsage);

window.editUsage = async function(id){
  const res = await fetch("/api/usages");
  const data = await res.json();
  const u = data.find(x=>x.id===id);
  const form = document.getElementById("usage-form");
  form.u_worker.value = u.worker;
  form.u_name.value = u.name;
  form.u_type.value = u.type;
  form.u_count.value = u.count;
  form.u_date.value = u.date;
  form.u_status.value = u.status;
  form.u_notes.value = u.notes;
  form.dataset.editId = id;
}

window.deleteUsage = async function(id){
  if(confirm("هل أنت متأكد من حذف هذا العنصر؟")){
    await fetch(`/api/usages/${id}`, {method:"DELETE"});
    loadUsages();
  }
}
