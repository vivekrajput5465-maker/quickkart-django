document.addEventListener('DOMContentLoaded',()=>{
  const main=document.getElementById('main-photo');
  document.querySelectorAll('[data-photo]').forEach(btn=>btn.addEventListener('click',()=>{if(!main)return;main.src=btn.dataset.photo;main.alt=btn.dataset.alt;document.querySelectorAll('[data-photo]').forEach(b=>b.classList.remove('selected'));btn.classList.add('selected');}));
  document.querySelectorAll('form[data-confirm]').forEach(form=>form.addEventListener('submit',e=>{if(!window.confirm(form.dataset.confirm))e.preventDefault();}));
});
