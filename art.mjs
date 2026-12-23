// A paisagem e o ícone são recursos vetoriais locais.
import {writeFileSync} from "node:fs"
let seed=4130
const rand=()=>((seed=(seed*1664525+1013904223)>>>0)/4294967296), rnd=(min,max)=>min+(max-min)*rand()
const path=(d,c,p='')=>`<path d="${d}" fill="${c}" ${p}/>`
const dot=(x,y,r,c,p='')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${p}/>`
const line=(d,c,w=1)=>path(d,'none',`stroke="${c}" stroke-width="${w}" stroke-linecap="round"`)
const oval=(x,y,r,h,c,p='')=>`<ellipse cx="${x}" cy="${y}" rx="${r}" ry="${h}" fill="${c}" ${p}/>`
const svg=(w,h,s)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${s}</svg>`.replace(/(\d+\.\d)\d+/g,'$1')
let a='<defs><linearGradient id="sun" x2="0" y2="1"><stop stop-color="#f4b65d"/><stop offset="1" stop-color="#faeac4"/></linearGradient><radialGradient id="fade"><stop offset=".59" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient><mask id="v"><ellipse cx="271" cy="142" rx="270" ry="99" fill="url(#fade)"/></mask></defs>'
a+=dot(246,102,53,'url(#sun)')
for (let [x,y,s] of [[152,67,1],[190,48,.7],[168,81,.54],[382,35,.6]]) a+=`<g transform="translate(${x} ${y}) scale(${s})">${line('M-9 -4 Q-4 -5 0 0 Q4 -8 12 -8','#54766a',1.8)}</g>`
for(let [x,y,l] of [[186,92,42],[201,88,48],[117,107,48],[258,77,64],[299,81,39]])a+=oval(x,y,l/2,1.3,'#fff7dd')
a+='<g mask="url(#v)">'
a+=path('M0 139L95 122 Q154 103 181 106 T239 109 L278 100 Q305 95 332 111 T480 134L550 200H0Z','#ced9c1')
a+=path('M-5 149 Q91 112 176 129T338 125T555 140V222H-5Z','#98b59a')
a+=path('M80 164 Q150 153 240 129T451 128L555 174V220H40Z','#80a182')
for(let i=0;i<220;i++){
 let x=rnd(0,540),y=144+Math.sin(x/90)*11
 a+=dot(x,y-rand()*6,rnd(2,7),['#61886c','#799a76','#8da97b'][i%3])
}
const pine=(x,y,h,w)=>path(`M${x-w} ${y}q-2 ${-h*.48} ${w} ${-h} q${w*1.35} ${h*.45} ${w} ${h}Z`,'#416e59')
for(let [x,h,w] of [[91,36,5],[106,57,6],[116,45,4],[214,38,5],[227,50,5],[236,29,4],[331,42,6],[473,36,5],[488,30,4]])a+=pine(x,153,h,w)
a+=path('M136 149V126L155 112L174 126V149Z','#ffebc9')+path('M174 126H209V149H174Z','#d4c393')+path('M129 129L154 110H191L213 127H173L155 114L135 129Z','#b85b35')+path('M182 114V103H188V117Z','#a85a37')
for(let [x,y] of [[143,130],[160,130],[181,131],[195,131],[152,119]])a+=path(`M${x} ${y}h4v6h-4Z`,'#565e42')
a+=path('M10 158 Q95 120 241 153T540 146V232H0Z','#afc78e')
for(let i=0;i<13;i++)a+=line(`M${55+i*12} 152q${(i-6)*9} 11 ${(i-7)*18} 45`,'#d7da97',4)
a+=path('M40 188 Q140 153 257 161 Q345 132 520 156L544 228H0Z','#739767')
a+=path('M173 147Q300 150 248 162 T285 214L353 217Q246 184 270 170T173 147','#ffe7b0')
for(let i=0;i<400;i++){
 let x=rnd(0,540),y=rnd(164,210)
 if(x<217||x>319)a+=oval(x,y,rnd(1.1,7),rnd(.4,1.3),['#628359','#9fbb72','#d0ca75','#4d8056'][i%4])
}
a+='</g>'
function tree(x,y,s){
 let b=oval(0,0,45,4,'#405e48','opacity=".32"')
 b+=path('M-12 0Q-3 -8 -5 -40L-37 -72L-23 -67L-3 -49L4 -89L10 -54L42 -78L19 -50L6 -40Q4 -6 15 0Z','#594930')
 let blobs=[[-36,-67,27],[0,-72,40],[38,-71,25],[-31,-93,27],[4,-106,33],[33,-93,21],[14,-66,25]]
 for(let [x,y,r] of blobs)b+=dot(x,y,r,'#225841')
 for(let j=0;j<800;j++){
  const [x,y,r]=blobs[j%blobs.length],theta=rand()*6.28,dist=Math.sqrt(rand())*r
  let u=x+Math.sin(theta)*dist,v=y+Math.cos(theta)*dist
  let c=['#124c3a','#24593f','#29654b','#3e7952','#528853','#729c57','#94ae5a'][Math.min(6,Math.max(0,Math.floor((-v-38-u*.4)/22+rnd(-2,2))))]
  b+=oval(0,0,rnd(2,6),rnd(1.2,3.8),c,`transform="translate(${u} ${v}) rotate(${rnd(-70,70)})"`)
 }
 b+=line('M-2 -34Q0 -53 -13 -78 M4 -42L25 -67M-3 -43L-33 -60','#635335',3)
 for(let [u,v] of [[-34,-99],[-11,-119],[20,-110],[6,-89],[-17,-83],[39,-85],[29,-58],[-41,-64],[-15,-56],[3,-70],[49,-69]])b+=dot(u,v,5.4,'#ec7926')+dot(u-1,v-1,4.2,'#ffb234')+dot(u-2,v-2,1.6,'#ffe28b')
 return `<g transform="translate(${x} ${y}) scale(${s})">${b}</g>`
}
a+=tree(115,170,.34)+tree(73,178,.26)+tree(440,171,.47)+tree(373,179,1.16)
for(let i=0;i<45;i++){
 let x=rnd(317,417),y=193-8*Math.cos(x/30)
 a+=line(`M${x} ${y}l${rnd(-5,5)} ${rnd(-10,-2)}`,['#3f7955','#718a47','#e3b046'][i%3],1.6)
}
writeFileSync('ui/pomar.svg',svg(540,221,a))
const emblem=path('M46 81C19 83 7 63 8 34C39 33 55 49 46 81Z','#80ac62')+path('M49 85C45 47 62 25 95 26C94 60 81 85 49 85Z','#27694d')+dot(36,18,12,'#ef9534')
writeFileSync('ui/mark.svg',svg(100,100,emblem))
let ic='<defs><linearGradient id="base" x2=".3" y2="1"><stop stop-color="#fffcf3"/><stop offset="1" stop-color="#e0e9ca"/></linearGradient></defs><rect x="101" y="101" width="822" height="822" rx="192" fill="url(#base)" stroke="#d8dfce" stroke-width="8"/><g transform="translate(145 194) scale(7.2)">'+emblem+'</g>'
writeFileSync('icon.svg',svg(1024,1024,ic))

