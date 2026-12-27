/* Original technical illustration. It marks levels only; fabric and pose are schematic. */
function plateArt(kind, belted, scale) {
  const gradient = (id, colours) => '<linearGradient id="'+id+'">'+colours.map((c,i)=>
    '<stop offset="'+(100*i/(colours.length-1))+'%" stop-color="'+c+'"/>').join('')+'</linearGradient>';
  const mirror = content => content+'<g transform="scale(-1 1)">'+content+'</g>';
  const hand = '<path fill="url(#skin)" d="M92 186 Q116 179 122 210 L137 316 Q145 343 146 378 L159 517 Q174 545 169 572 L159 600 Q155 603 155 587 L160 561 150 550 145 571 Q141 578 139 570 L140 540 143 519 115 393 Q111 383 112 361 L90 269 84 213 Z"/><path d="M157 540 Q167 558 162 577 M164 555l-1 24" fill="none" stroke="#ad7556" stroke-width="1"/>';
  const trousers = '<path fill="url(#pants)" stroke="#776657" d="M-78 376H78 Q116 430 108 535 L121 959 Q72 971 15 959 L0 541 -15 959 Q-72 971 -121 959 L-108 535 Q-116 430 -78 376Z"/>'+
    mirror('<path d="M55 405 Q78 484 64 663 L77 957 M91 417 Q82 446 63 459M12 880 L21 741" fill="none" stroke="#5d4c40" stroke-opacity=".35" stroke-width="2"/><path d="M78 428Q92 637 86 956L108 955 92 532Z" opacity=".11" fill="#534439"/>')+
    '<path d="M-83 397H83M0 398v77q15-1 15-30v-46" fill="none" stroke="#635446" stroke-opacity=".65"/>';
  const arms = mirror(hand);
  const legs=mirror('<path d="M9 508 110 526 87 710Q100 765 80 841L65 949 71 972H34L36 940Q36 860 28 808L27 713Z" fill="url(#skin)"/><path d="M36 944Q50 987 66 944L80 976Q89 999 60 1000H42Q20 996 32 963Z" fill="#392f30"/><path d="M38 977Q58 969 76 976" stroke="#977665" stroke-width="2" fill="none"/>');
  const upper = '<path d="M-30 98H30L31 141Q36 157 91 172L111 188 85 295 65 348 -66 348 -103 235 -106 182 -44 156Q-26 153 -30 98Z" fill="url(#skin)"/><path d="M-29 114L30 102 30 134 -12 168 -29 148Z" fill="#905a43" opacity=".33"/>';
  const face = '<path d="M-48 83Q-65 18-21 7 11-11 45 18 67 34 48 94L32 119H-35Z" fill="#3c302e"/><path d="M-45 60Q-62 50-52 82L-41 92M44 60Q62 50 51 84L41 95" fill="#cd997e"/><path d="M-43 63 Q-36 45-18 25 14 54 46 56L42 95 Q36 112 8 129 Q0 134 -12 127 Q-46 105 -43 63Z" fill="url(#skin)"/><path d="M-49 61 Q-39 17-11 17 Q4 30 47 44M-42 32Q-14 3 21 15" stroke="#896957" stroke-width="2" fill="none" opacity=".6"/><path d="M-28 77q8 5 17 1m21 0q11 4 18-1M-2 80l-4 15 7 2M-10 108q9 5 21-1" stroke="#855546" stroke-width="1.7" fill="none"/>'+mirror('<circle cx="48" cy="90" r="5" fill="#ffebba" stroke="#936744"/>');
  const dress = mirror('<path d="M32 151 107 177Q122 181 134 216L150 281 95 298 69 230Z" fill="url(#wine)"/><path d="M103 286 146 272M96 204 Q99 254 117 287" stroke="#dda094" opacity=".45" fill="none" stroke-width="2"/>')+
    '<path d="M-41 155 -101 177Q-89 216-95 259Q-95 290-71 370L-79 405Q-115 455-124 587L-157 823Q-119 847-69 846L-9 856Q50 863 93 841L151 834Q137 707 123 567Q116 472 77 400L70 375Q98 296 95 257L102 177 42 155 0 249Z" fill="url(#wine)" stroke="#6b2539" stroke-width="1.7"/>'+
    '<path d="M-76 396 Q-27 494 -35 653L-35 845 -102 842Q-42 647-76 396M-90 435Q-135 732 -113 843L-157 823ZM52 399Q118 627 58 851L100 836ZM16 401Q58 625 3 856L37 853Z" fill="#36182c" opacity=".21"/>'+
    '<path d="M-41 155 Q-8 255 70 377 Q4 460 -26 669L-55 849Q-96 852-153 822 Q-115 456-73 396L-89 294 Q-99 260-93 214L-99 178Z" fill="url(#fold)" stroke="#562034" stroke-width="2"/>'+
    '<path d="M40 157 2 249 -40 157M-39 157Q23 287 70 377Q-2 522-51 847M-77 417Q-92 551-131 804M-31 420Q-24 580-80 824M80 433Q113 661 121 821M-85 266Q-18 298 48 352M-46 189Q-39 265 6 299" stroke="#e0a9a0" stroke-opacity=".47" fill="none" stroke-width="2"/>'+
    '<path d="M-73 363Q-7 380 73 361L78 390Q0 405-77 389Z" fill="#602138"/><path d="M-73 368Q6 384 71 369L77 382Q23 398-74 380Z" fill="#a14a5f"/><path d="M66 380Q110 344 119 380L81 395Q98 451 133 518L107 525Q81 467 69 397L54 550 35 535 57 396Q12 398 13 374L55 374Z" fill="url(#wine)" stroke="#552034" stroke-width="2"/><ellipse cx="67" cy="383" rx="14" ry="15" fill="#7e2942"/>';
  const jacket = kind==='jacket';
  const cloth = jacket ? 'url(#olive)' : 'url(#ivory)';
  const shirt = mirror('<path d="M42 157 109 180Q122 180 128 217L145 343 165 508 131 515 102 389 91 281 65 228Z" fill="'+cloth+'" stroke="#796b5f" stroke-width="2"/><path d="M129 489 165 481 167 508 134 515Z" fill="'+cloth+'" stroke="#7b7268"/><path d="M124 368l12 9-16 7m13 59 16 24" stroke="#645a4b" stroke-width="2" opacity=".5" fill="none"/>')+
    '<path d="M-39 153 -106 178 -95 293 -88 379 -99 481 Q-54 501 0 492 Q41 502 99 481L88 379 95 293 106 178 39 153 0 222Z" fill="'+cloth+'" stroke="#645844" stroke-width="2"/>'+
    mirror('<path d="M0 225 31 137 60 165 47 222 29 191Z" fill="'+cloth+'" stroke="#7b7166" stroke-width="2"/><path d="M87 265 69 371 78 470M93 281Q70 347 55 353" fill="none" stroke="#5a5345" opacity=".27" stroke-width="2"/>')+
    '<path d="M-7 211v277M8 211v279" stroke="#67584c" fill="none"/>'+[246,295,344,393,442].map(y=>'<circle cy="'+y+'" r="4" fill="#63523e"/>').join('')+
    (jacket?mirror('<path d="M23 241H80L78 311Q50 327 23 311Z M23 240V256L51 266 80 256V240ZM21 384H80V457H21Z" stroke="#494d38" stroke-width="2" fill="#7c8068"/><circle cx="51" cy="256" r="4" fill="#c6a575"/>'):'<path d="M25 242H78V296L52 305 25 296Z" stroke="#9f8d7a" fill="none" stroke-width="2"/>');
  const vest = '<path d="M-48 159Q0 270 48 159L83 170Q70 222 95 252L78 379H-78L-95 252Q-70 222-83 170Z" fill="url(#ivory)" stroke="#90796a" stroke-width="1.6"/>';
  const defs = '<defs>'+gradient('skin',['#bd856e','#e6bda1','#f3d0b1','#e0aa88','#ba846d'])+
    gradient('wine',['#561e34','#8b324a','#a75062','#79283f','#9d3e51','#591e37'])+
    gradient('fold',['#762539','#ad5364','#90384e','#692038','#9f4058','#6b1f37'])+
    gradient('ivory',['#bcafa0','#fffaf0','#eee5d9','#fdf8e9','#b9ac9c'])+
    gradient('olive',['#515a47','#858971','#6d735a','#90947a','#48543d'])+
    gradient('pants',belted||kind==='trousers'?['#28262d','#44404a','#282832','#514d55','#24232a']:['#947f69','#c9b9a2','#af9f8b','#cdbda8','#a08f79'])+'</defs>';
  return defs+'<ellipse cx="500" cy="1218" rx="213" ry="17" fill="#64432e" opacity=".11"/><g transform="translate(500 62) scale('+1.156*scale+' 1.156)">'+legs+upper+face+arms+(kind==='dress'?dress:kind==='trousers'?vest+trousers:trousers+shirt)+'</g>';
}
