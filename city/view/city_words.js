// Fixed interface text only. Mongolian is machine-written and needs review.
function cityWords() {
  const words={
    intro:['A computer simulation of one of 20 learned mornings, with 30 % of the cars, from 08:00 to 09:30.','20 удаагийн суралцсан өглөөгөөс нэгийг, машины 30 %-тайгаар 08:00–09:30 цагт харуулсан компьютерын загвар.'],
    random:['Take me to a random car','Санамсаргүй машин үзэх'],
    longest:['Longest wait now','Хамгийн удаан зогссон машин'],
    queue:['Biggest queue now','Хамгийн урт дараалал'],
    all:['Whole city','Бүх хот'],
    reset:['City centre','Хотын төв'],
    evidenceTitle:['How we know this','Үүнийг хэрхэн мэдсэн бэ'],
    queueTitle:['Longest queues now','Одоогийн хамгийн урт дарааллууд'],
    carLabel:['Car number','Машины дугаар'],find:['Find','Хайх'],
    colourLabel:['Road colours','Замын өнгө'],speedLabel:['Speed','Хурд'],
    back:['Existing map and 11 recordings','Өмнөх газрын зураг ба 11 бичлэг'],
    sampleLink:['Open the five-minute district sample','Дүүргийн таван минутын жишээг нээх'],
    exploreTitle:['Explore the morning','Өглөөний хөдөлгөөнийг үзэх'],
    legend:['Blue: moving · orange: slow · red: standing · grey: no cars recorded','Цэнхэр: явж байна · улбар: удаан · улаан: зогссон · саарал: машин бүртгэгдээгүй'],
    language:['Монгол','English']
  };
  let mongolian=false;
  window.cityWord=t=>mongolian?({Play:'Тоглуулах',Pause:'Зогсоох'}[t]||t):t;
  document.getElementById('language').onclick=()=>{
    mongolian=!mongolian;
    document.getElementById('play').textContent=window.cityWord(window.__cityExplorer?.state.playing?'Pause':'Play');
    for(const [id,pair] of Object.entries(words)){const e=document.getElementById(id);if(e)e.textContent=pair[mongolian?1:0];}
    document.getElementById('translation').textContent=mongolian?'Монгол орчуулгыг машинаар бичсэн; хүн шалгах шаардлагатай. Machine-written Mongolian; needs review.':'';
  };
}
