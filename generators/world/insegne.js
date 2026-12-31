// Painted shop fascia, suspended emblems and hand-numbered ceramic plaques
// share the existing road sign texture. No extra material or draw calls.
export const signRows=32;
export const shops=[];
const fish='M-30 0 Q0 -36 46 0 Q0 36 -30 0 L-49 18 V-18 Z M24 -3 H26';
const trades=[
  ['VOĆE I POVRĆE','OPG  POD  LUKOVIMA','#1f4a3b','#fbe3a8','M-45 -8 Q-4 -57 52 -18 Q20 45 -45 -8 M-41 -6 L34 -17'],
  ['VINOTEKA','VINO  •  MASLINOVO  ULJE','#4a1f2a','#f3e2bd','M-20 -38 H20 Q27 4 0 6 Q-27 4 -20 -38 M0 6 V34 M-18 36 H18 M-23 -14 H23'],
  ['SUVENIRI','KERAMIKA  •  LAVANDA','#244f7d','#fbf3df','M-16 -40 H16 L12 -21 C55 0 32 30 18 35 H-18 C-32 30 -55 0 -12 -21 Z M-30 0 H30 M-25 18 H25'],
  ['CAFFE BAR','NA  RIVI','#22343d','#f6efdf','M-43 -11 H26 Q26 34 -8 34 Q-43 34 -43 -11 M26 -6 C59 -23 53 25 23 17 M-11 -22 Q-23 -30 -9 -41'],
  ['TRŽNICA','DOMAĆI  PROIZVODI','#3e4a2c','#f4e8c4','M-35 36 Q-13 -17 33 -35 M-17 4 Q-53 -4 -42 -34 Q-9 -24 -17 4 M2 -14 Q44 -23 40 5 Q10 12 2 -14'],
  ['PEKARA','KRUH  •  BUREK  •  PECIVO','#6b3b1e','#ffe6b4','M0 39 V-35 M0 22 Q-35 16 -29 -3 Q-5 0 0 22 Q35 16 29 -3 Q5 0 0 22 M0 -6 L-21 -27 M0 -6 L21 -27'],
  ['LAN I LAVANDA','RUČNI  RAD','#51476f','#f2ecf4','M0 40 V-12 M-10 -8 L0 -17 L10 -8 M-10 -20 L0 -29 L10 -20 M-7 -31 L0 -39 L7 -31 M0 24 L-19 8 M0 24 L19 8'],
  ['KONOBA','KOD  BARBE','#20303a','#e9cf9c','M-37 -36 H37 Q37 9 0 9 Q-37 9 -37 -36 M-35 -17 H35 M0 10 V36 M-21 36 H21'],
  // further along the texture
  ['LJEKARNA','STARA  LUKA','#f0efe6','#1c7048','M-13 -38 H13 V-13 H38 V13 H13 V38 H-13 V13 H-38 V-13 H-13 Z'],
  ['SLASTIČARNA','SLADOLED  •  KOLAČI','#f3ead9','#8a3a4a','M-24 -8 Q-30 -40 0 -40 Q30 -40 24 -8 Z M-20 -4 L0 40 L20 -4 M-10 -4 L6 24 M10 -4 L-6 24'],
  ['POŠTA','STARA  LUKA','#e8b92e','#20386a','M-40 -26 H40 V26 H-40 Z M-40 -26 L0 6 L40 -26'],
  ['RIBARNICA','SVJEŽA  RIBA','#1d5a73','#eef6ee',fish]
];
/** Where a trade's board is painted. */
const boardRow=id=>id<8?7+id:13+id;

export function paintShops(g) {
  trades.forEach(([name,sub,bg,fg,path],id)=>{
    g.save();
    g.translate(0,256*boardRow(id));
    g.fillStyle=bg;g.fillRect(0,0,1024,256);
    g.fillStyle=g.strokeStyle=fg;
    g.lineWidth=4;g.strokeRect(13,13,747,230);g.strokeRect(781,13,230,230);
    g.lineWidth=1.6;g.strokeRect(23,23,727,210);
    g.textAlign='center';g.textBaseline='middle';
    g.font='bold 111px Georgia';g.fillText(name,386,102,658);
    g.font='bold 38px Georgia';g.fillText(sub,386,191,500);
    g.fillRect(48,188,56,3);g.fillRect(668,188,56,3);
    g.translate(896,128);
    g.lineWidth=4;g.beginPath();g.arc(0,0,97,0,Math.PI*2);g.stroke();
    g.scale(1.42,1.42);g.lineJoin=g.lineCap='round';
    // Canvas implementations in the offline exporter do not require a
    // global Path2D constructor.
    const parts=path.match(/[A-Z]|-?\d+/g);
    let i=0,x=0,y=0;
    const n=()=>Number(parts[i++]);
    g.beginPath();
    while(i<parts.length) {
      switch(parts[i++]) {
        case 'M': g.moveTo(x=n(),y=n());break;
        case 'L': g.lineTo(x=n(),y=n());break;
        case 'V': g.lineTo(x,y=n());break;
        case 'H': g.lineTo(x=n(),y);break;
        case 'Q': g.quadraticCurveTo(n(),n(),x=n(),y=n());break;
        case 'C': g.bezierCurveTo(n(),n(),n(),n(),x=n(),y=n());break;
        case 'Z': g.closePath();break;
      }
    }
    g.stroke();g.restore();
  });
  for(let n=0;n<16;n++){
    g.save();g.translate((n%8)*128,3840+Math.floor(n/8)*128);
    g.fillStyle='#1f4c8c';g.fillRect(0,0,128,128);
    g.strokeStyle=g.fillStyle='#f5f3ea';g.lineWidth=4;g.strokeRect(9,9,110,110);
    g.textAlign='center';g.textBaseline='middle';
    g.font='bold 74px Arial';g.fillText(String(n+1),64,68);
    g.restore();
  }
  const chalk=[
    ['S tržnice','Smokve','Naranče','Mandarine','Domaći med'],
    ['Degustacija','Plavac mali','Pošip','Prošek','Maslinovo ulje'],
    ['Suveniri','Keramika','Lavanda','Bijeli kamen','Ručni rad'],
    ['Caffe bar','Espresso','Bijela kava','Limunada','Sladoled'],
    ['Danas','Rajčice','Tikvice','Srdele','Blitva'],
    ['Iz peći','Domaći kruh','Burek sa sirom','Fritule','Kroštule'],
    ['Ručni rad','Lan','Vez','Čipka','Lavanda'],
    ['Jelovnik','Crni rižoto','Brudet','Peka','Pršut i paški sir']
  ];
  for(const [i,[title,...items]] of chalk.entries()){
    g.save();g.translate(256*(i%4),4096+512*Math.floor(i/4));
    g.fillStyle='#162322';g.fillRect(0,0,256,512);
    g.lineWidth=1.5;g.strokeStyle='#c7b67b';g.strokeRect(12,12,232,488);
    g.textAlign='center';g.textBaseline='middle';
    g.fillStyle='#ffe6a8';g.font='bold italic 38px Georgia';g.fillText(title,128,61,205);
    g.fillRect(36,102,184,2);
    g.fillStyle='#fff9db';g.font='italic 29px Georgia';
    items.forEach((s,n)=>{
      g.fillText(s,128,153+68*n,199);
      g.fillRect(126,186+68*n,4,2);
    });
    g.fillStyle='#e0b576';g.font='bold 17px Georgia';g.fillText(trades[i][0],128,460,185);
    g.fillRect(36,416,184,2);
    for(let j=0;j<6;j++){
      g.save();g.translate(128+(j-2.5)*15,408-Math.abs(j-2.5)*3);
      g.rotate(j<3?-.8:.8);g.beginPath();g.ellipse(0,0,3,8,0,0,Math.PI*2);g.fill();g.restore();
    }
    g.restore();
  }
  // Curved paper bands. The gilded borders sit inside the mip gutters.
  const labels=[
    ['Ulje','MASLINOVO','#2f4b24','#e2d9af'],['Plavac','MALI','#642331','#ece0be'],
    ['Naranča','DŽEM','#9e3917','#ffedbf'],['Limun','DŽEM','#315124','#f5dd90'],
    ['Smokva','PEKMEZ','#67334a','#f2e3c9'],['Rajčica','UMAK','#962b1f','#eddbb6'],
    ['Masline','U ULJU','#324739','#e5dfbf'],['Med','OD LAVANDE','#5f4a86','#f6dfa6']
  ];
  labels.forEach(([title,sub,ink,bg],i)=>{
    g.save();g.translate(i*128,5120);g.scale(1,2);
    g.fillStyle=bg;g.fillRect(0,0,128,128);
    g.strokeStyle=g.fillStyle=ink;g.lineWidth=3;g.strokeRect(6,8,116,112);
    g.textAlign='center';g.textBaseline='middle';
    g.beginPath();g.arc(64,37,19,0,Math.PI*2);g.fill();
    g.fillStyle=bg;g.font='bold italic 26px Georgia';g.fillText(title[0],64,37);
    g.fillStyle=ink;g.font='bold italic 26px Georgia';g.fillText(title,64,74,94);
    g.font='bold 11px Georgia';g.fillText(sub,64,100,92);
    g.restore();
  });
  // Rooms to let: the blue plaque every second house on the coast has.
  g.save();g.translate(0,256*25);g.textAlign='center';g.textBaseline='middle';
  for(const [x,title,sub] of [[0,'SOBE','ZIMMER  •  ROOMS'],[512,'APARTMANI','APARTMENTS  •  ZIMMER']]){
    g.fillStyle=x?'#f1eee2':'#1f4c8c';g.fillRect(x,0,512,256);
    g.strokeStyle=g.fillStyle=x?'#20457c':'#f5f3ea';g.lineWidth=5;g.strokeRect(x+14,14,484,228);
    g.font='bold 100px Arial';g.fillText(title,x+256,100,430);
    g.font='bold 42px Arial';g.fillText(sub,x+256,192,410);
  }
  // The mountain hut's board, and the flag.
  g.translate(0,256);
  g.fillStyle='#dcd6c4';g.fillRect(0,0,768,256);
  g.fillStyle='#b3201c';g.fillRect(0,0,768,22);g.fillRect(0,234,768,22);
  g.fillStyle='#0c0c0a';g.font='bold 88px Arial';g.fillText('PLANINARSKI DOM',384,88,700);
  g.font='bold 70px Arial';g.fillText('BOROVA ŠUMA',384,178,500);
  for(const x of [76,692]){
    for(const [r,c] of [[37,'#b3201c'],[20,'#fbfaf4']]){g.fillStyle=c;g.beginPath();g.arc(x,176,r,0,Math.PI*2);g.fill();}
  }
  g.translate(768,0);
  for(const [i,c] of ['#d0101c','#f6f5f0','#17318c'].entries()){g.fillStyle=c;g.fillRect(0,i*85.4,256,86);}
  // half as wide as high here, because the cell is stretched to twice its width
  const shield=()=>{g.beginPath();g.moveTo(95,78);g.lineTo(161,78);g.lineTo(161,160);g.quadraticCurveTo(160,200,128,208);g.quadraticCurveTo(96,200,95,160);g.closePath();};
  g.save();shield();g.clip();
  for(let i=0;i<5;i++)for(let j=0;j<5;j++){g.fillStyle=(i+j)%2?'#f6f5f0':'#d0101c';g.fillRect(95+i*13.2,78+j*26,13.4,26.2);}
  g.restore();
  for(const [i,c] of ['#8cc3e8','#17318c','#4c86cc','#8cc3e8','#17318c'].entries()){
    g.fillStyle=c;g.fillRect(128+(i-2)*14.5-6.7,51+Math.abs(i-2)*3.4,13.4,25);
    g.fillStyle='#e8bf3c';g.fillRect(128+(i-2)*14.5-3,58+Math.abs(i-2)*3.4,6,9);
  }
  g.restore();
}

/** Where the Croatian flags fly: hoist at (x, y, z), width w, half as high. The game hangs the cloth, so that it follows the wind. */
export const flags=[];
export function flag(m,x,y,z,w){
  const e=m.matrix.elements;
  flags.push([e[0]*x+e[4]*y+e[8]*z+e[12],e[1]*x+e[5]*y+e[9]*z+e[13],e[2]*x+e[6]*y+e[10]*z+e[14],w]);
}

export function enamel(m,x,y,z,w,h,kind,slot,part='name'){
  const number=part==='number';
  const board=part==='slate';
  const rooms=part==='rooms', hut=part==='hut';
  const u=board?(slot%4)/4:number?(slot%8)/8:rooms?(slot%2)/2:part==='icon'?.75:0;
  const v=board?16+Math.floor(slot/4)*2:number?15+Math.floor(slot/8)*.5:rooms?25:hut?26:boardRow(slot);
  const width=number?.125:rooms?.5:part==='icon'||board?.25:.75;
  const top=1-(v+.012)/signRows,bottom=1-(v+(board?2:number?.5:1)-.012)/signRows;
  m.plate(x,y,z,w,h,[1,1,1],kind).lastUVs([[u+.003,bottom],[u+width-.003,bottom],
    [u+width-.003,top],[u+.003,top]]);
}
