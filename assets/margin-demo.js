"use strict";
function calculateMargin(price,previous,next,target){
  const cents=(s)=>/^\d{1,8}(?:\.\d{1,2})?$/.test(s)?Math.round(Number(s)*100):NaN;
  const p=cents(price),o=cents(previous),n=cents(next),t=cents(target);
  if(!(p>0&&o>0&&n>0&&t>=0&&t<10000))return null;
  const d=10000-t;
  return {before:(p-o)/p*100,after:(p-n)/p*100,floor:Math.floor((n*10000+d-1)/d)/100,below:(p-n)*10000<p*t};
}
(function(){const ids=["margin-price","margin-old","margin-new","margin-target"];const fields=ids.map(id=>document.getElementById(id));const out=id=>document.getElementById(id);function render(){const r=calculateMargin(...fields.map(f=>f.value.trim()));if(!r){for(const id of ["margin-before","margin-after","margin-floor"])out(id).textContent="—";out("margin-status").textContent="Enter positive prices and costs (up to two decimals) and a target from 0 to 99.99%.";return;}out("margin-before").textContent=r.before.toFixed(2)+"%";out("margin-after").textContent=r.after.toFixed(2)+"%";out("margin-floor").textContent=r.floor.toFixed(2);out("margin-status").textContent=r.below?"Below target — review the price or supplier cost.":"Meets target under these assumptions.";}fields.forEach(f=>f.addEventListener("input",render));render();})();
