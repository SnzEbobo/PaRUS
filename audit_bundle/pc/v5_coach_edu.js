const SKIPPER_EXAM_QUESTIONS = new Array(
  {
    q: "1. Как изменяется метацентрическая высота (остойчивость) яхты при подъёме груза на топе мачты?",
    opts: new Array("Уменьшается (центр тяжести поднимается вверх)", "Увеличивается", "Не изменяется"),
    ans: 0,
    exp: "Раздел 2.3.1: Подвешенный или поднятый груз переносит центр тяжести в точку подвеса, снижая начальную остойчивость."
  },
  {
    q: "2. Чем ортодромия отличается от локсодромии на меркаторской навигационной карте?",
    opts: new Array("Ортодромия — кратчайшее расстояние по дуге большого круга, пересекает меридианы под разными углами", "Локсодромия всегда короче ортодромии", "Ортодромия изображается прямой линией на карте Меркатора"),
    ans: 0,
    exp: "Раздел 5.1.1: Локсодромия идёт постоянным курсом (прямая на меркаторской карте), а ортодромия — кратчайший путь."
  },
  {
    q: "3. На какой диапазон частот и районов рассчитана связь УКВ в системе ГМССБ (район А1)?",
    opts: new Array("Морской УКВ-диапазон (156–174 МГц, 16-й канал бедствия и ЦИВ 70-й канал) в пределах 20–30 миль от береговых станций", "Только спутниковая связь Инмарсат", "Средние волны до 500 миль"),
    ans: 0,
    exp: "Раздел 9.3–9.4: Район А1 ГМССБ обеспечивается береговыми УКВ-станциями с ЦИВ (70 канал) и радиотелефонией (16 канал)."
  },
  {
    q: "4. Какой сигнал по радиотелефону передаётся при непосредственной угрозе гибели яхты и экипажа?",
    opts: new Array("MAYDAY (3 раза)", "PAN-PAN (3 раза)", "SECURITE (3 раза)"),
    ans: 0,
    exp: "Раздел 9.2: MAYDAY — сигнал бедствия (угроза жизни/судну), PAN-PAN — сигнал срочности, SECURITE — безопасности."
  },
  {
    q: "5. Какие штормовые паруса входят в обязательный комплект для категорий морских гонок и прибрежного плавания?",
    opts: new Array("Трисель и штормовой стаксель", "Только зарифленный генуэзский стаксель", "Спинакер из плотной ткани"),
    ans: 0,
    exp: "Раздел 10.3: Штормовой трисель (ставится без гика) и штормовой стаксель яркого сигнального цвета."
  },
  {
    q: "6. Какое действие категорически запрещено при оказании первой помощи пострадавшему с тяжёлой гипотермией (переохлаждением)?",
    opts: new Array("Активно растирать конечности, давать алкоголь и резко согревать в горячей воде", "Укрыть сухим одеялом/термоодеялом и дать тёплое сладкое питьё (если в сознании)", "Контролировать дыхание и пульс"),
    ans: 0,
    exp: "Раздел 10.8 и 11.1.3: Резкое согревание периферии вызывает приток холодной крови к сердцу и остановку кровообращения."
  },
  {
    q: "7. Что предписывает МППСС-72 при встрече парусной яхты с судном, занятым ловом рыбы или ограниченным в возможности маневрировать?",
    opts: new Array("Парусная яхта обязана уступить дорогу", "Судно с механическим двигателем всегда уступает парусному", "Расходятся только левыми бортами"),
    ans: 0,
    exp: "Раздел 12.1 и Правило 18 МППСС-72: Парусное судно уступает судам, лишённым возможности управляться, ограниченным в маневре и занятым ловом рыбы."
  },
  {
    q: "8. Какой юридический статус имеет капитан спортивной парусной яхты при происшествии на борту в плавании согласно КТМ РФ?",
    opts: new Array("Выполняет функции органа дознания, удостоверяет факты в судовом журнале", "Не имеет никаких процессуальных полномочий", "Подчиняется только старшему матросу"),
    ans: 0,
    exp: "Раздел 12.5: По Кодексу торгового мореплавания РФ капитан является органом дознания на судне."
  },
  {
    q: "9. О чём свидетельствует быстрое падение атмосферного давления (барическая тенденция) с одновременным затягиванием неба перисто-слоистыми облаками?",
    opts: new Array("О приближении тёплого фронта и скором усилении ветра с осадками", "Об установлении устойчивого антициклона и штиля", "О понижении влажности воздуха"),
    ans: 0,
    exp: "Раздел 8.1–8.3: Падение барометра и перисто-слоистая облачность — классический признак приближения фронтального раздела."
  },
  {
    q: "10. Как определяется поправка магнитного компаса в море без береговых створных знаков?",
    opts: new Array("По пеленгу восхода/захода Солнца или низкой звезды с расчётом истинного азимута по таблицам ТВА/МАЕ", "Только по скорости лага", "По показаниям эхолота"),
    ans: 0,
    exp: "Раздел 13.3: Сравнение компасного пеленга светила с табличным истинным азимутом даёт общую поправку компаса."
  }
);

const _origCoachForEdu = renderV5CoachZone;
renderV5CoachZone = async function () {
  await _origCoachForEdu();
  const body = document.getElementById("v5-modal-body");
  if (!body) return;
  const bar = document.createElement("div");
  bar.className = "panel-section";
  bar.style.marginTop = "12px";
  bar.innerHTML =
    "<div class='section-header'><h3>📘 Учебно-методический комплекс ВФПС: «Яхтенный капитан прибрежного плавания»</h3>" +
    "<div class='row-inline'><button class='btn btn-primary btn-sm' id='ce-btn-course'>📖 Программа и конспект (12 тем)</button>" +
    "<button class='btn btn-warning btn-sm' id='ce-btn-test'>📝 ТЕСТЫ (Квалификационный экзамен)</button></div></div>" +
    "<div id='ce-content-box' style='margin-top:8px;'></div>";
  body.appendChild(bar);
  document.getElementById("ce-btn-course").onclick = renderSkipperCourseView;
  document.getElementById("ce-btn-test").onclick = renderSkipperTestView;
  renderSkipperCourseView();
};

function renderSkipperCourseView() {
  const box = document.getElementById("ce-content-box");
  if (!box) return;
  box.innerHTML =
    "<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:8px;font-size:12px;'>" +
    "<div class='rrs-box'><b>1. Теория и остойчивость яхты:</b><br>Влияние подвешенного груза и свободной поверхности воды в трюме на метацентрическую высоту; аварийная посадка и остойчивость на мели; обслуживание СЭУ и АКБ.</div>" +
    "<div class='rrs-box'><b>2. Навигация и гидрометеорология:</b><br>Меркаторская проекция, локсодромия и ортодромия, корректура карт, барические тенденции фронтов, расчёт приливов и течений, поправка компаса по светилам (ТВА/МАЕ).</div>" +
    "<div class='rrs-box'><b>3. Связь ГМССБ и выживание на море:</b><br>Районы А1/А2, сигналы MAYDAY / PAN-PAN / SECURITE, штормовые паруса (трисель, штормовой стаксель), борьба с водой и пожаром, маневр MOB, помощь при гипотермии.</div>" +
    "<div class='rrs-box'><b>4. Морское право и аттестация ВФПС:</b><br>МППСС-72, СОЛАС, ИАМСАР, КТМ РФ (статус капитана и судового журнала), страхование ответственности, оформление Экзаменационного листа для Квалификационной комиссии ВФПС.</div></div>";
}

async function renderSkipperTestView() {
  const box = document.getElementById("ce-content-box");
  if (!box) return;
  const stData = await apiJson("/api/v5/coach/students").catch(() => ({ students: new Array() }));
  const stOpts =
    "<option value='0'>-- Самопроверка тренера / преподавателя --</option>" +
    (stData.students || new Array())
      .map(s => "<option value='" + s.id + "'>" + s.full_name + " (" + s.sail_number + ")</option>")
      .join("");
  const qHtml = SKIPPER_EXAM_QUESTIONS.map((item, idx) => {
    const opts = item.opts
      .map((o, oi) => "<label style='display:block;margin:3px 0;cursor:pointer;'><input type='radio' name='sq-" + idx + "' value='" + oi + "'> " + o + "</label>")
      .join("");
    return (
      "<div style='background:#0f172a;border:1px solid #334155;border-radius:6px;padding:8px;margin-bottom:6px;'>" +
      "<div style='font-weight:700;color:#e2e8f0;margin-bottom:4px;'>" + item.q + "</div>" +
      "<div style='font-size:12px;'>" + opts + "</div>" +
      "<div id='sq-exp-" + idx + "' style='font-size:11px;margin-top:4px;'></div></div>"
    );
  }).join("");
  box.innerHTML =
    "<div class='row-inline' style='margin-bottom:8px;justify-content:space-between;'>" +
    "<div class='row-inline'><span>Экзаменуемый:</span><select id='ce-test-student' class='dark-input' style='width:240px;'>" + stOpts + "</select></div>" +
    "<button class='btn btn-success btn-sm' onclick='gradeSkipperExamTest()'>✔ Проверить ответы и записать в журнал</button></div>" +
    "<div id='ce-test-score' style='margin-bottom:8px;font-weight:800;'></div>" +
    "<div style='max-height:320px;overflow-y:auto;'>" + qHtml + "</div>";
}

async function gradeSkipperExamTest() {
  let okCnt = 0;
  SKIPPER_EXAM_QUESTIONS.forEach((item, idx) => {
    const sel = document.querySelector("input[name='sq-" + idx + "']:checked");
    const expEl = document.getElementById("sq-exp-" + idx);
    const val = sel ? Number(sel.value) : -1;
    if (val === item.ans) {
      okCnt++;
      if (expEl) {
        expEl.style.color = "#4ade80";
        expEl.textContent = "✔ Верно! " + item.exp;
      }
    } else {
      if (expEl) {
        expEl.style.color = "#f87171";
        expEl.textContent = "✕ Ошибка. " + item.exp;
      }
    }
  });
  const pct = Math.round((okCnt / SKIPPER_EXAM_QUESTIONS.length) * 100);
  const passed = pct >= 80;
  const scEl = document.getElementById("ce-test-score");
  if (scEl) {
    scEl.style.color = passed ? "#4ade80" : "#facc15";
    scEl.textContent =
      "Результат экзамена ВФПС: " + okCnt + " из " + SKIPPER_EXAM_QUESTIONS.length + " (" + pct + "%) — " +
      (passed ? "ЗАЧЁТ СДАН!" : "ТРЕБУЕТСЯ ПОВТОРНАЯ ПОДГОТОВКА (< 80%)");
  }
  const sid = Number((document.getElementById("ce-test-student") && document.getElementById("ce-test-student").value) || 0);
  if (sid > 0) {
    await apiJson("/api/v5/coach/training", {
      method: "POST",
      body: JSON.stringify({
        student_id: sid,
        duration_min: 45,
        distance_km: 0,
        notes: "Экзамен Яхтенный капитан ВФПС: " + pct + "%"
      })
    });
  }
}


const _prevCourseView = renderSkipperCourseView;
renderSkipperCourseView = function () {
    _prevCourseView();
    const box = document.getElementById("ce-content-box");
    const grid = box && box.firstElementChild;
    if (grid && !grid.dataset.extCourses) {
        grid.dataset.extCourses = "1";
        grid.innerHTML += "<div class='rrs-box'><b>5. Базовый курс рулевого (А.Б.С. Морская академия, 1–10 уз):</b><br>Постановка парусов (левентик -> грот -> стаксель; уборка: стаксель -> левентик -> грот), курсы (бейдевинд 40°, галфвинд 90°, бакштаг 135°, фордевинд 180°), коридор лавировки 10–20%, поворот фордевинд «змейкой».</div>" +
            "<div class='rrs-box'><b>6. Программы ВФПС «Рулевой яхты 22 кв.м.» и «Day Skipper»:</b><br>Теория: 36ч (22 кв.м., 8 вопросов, 2 попытки) и 101ч (Day Skipper, проходной балл >=70%). Практика: 48ч, 12 упражнений (средний балл >=3.5, 8 морских узлов), ветер 3–7 б. Бофорта, контроль 6 грубых ошибок (СНО, МППСС, MOB).</div>";
    }
};


const _prevCourseViewOsr = renderSkipperCourseView;
renderSkipperCourseView = function () {
    _prevCourseViewOsr();
    const box = document.getElementById("ce-content-box");
    const grid = box && box.firstElementChild;
    if (grid && !grid.dataset.osrAdded) {
        grid.dataset.osrAdded = "1";
        grid.innerHTML += "<div class='rrs-box'><b>7. Безопасность морских гонок (WS OSR 2026–2027, Прил. G/H/J/ex-P):</b><br>Категории гонок 0–4 и App B/C; штормовые паруса (трисель 17.5% P×E, штормовой стаксель 5% IG²); спасжилеты 150N/50N; маневр MOB «Быстрая остановка» (12 шагов); протокол помощи при гипотермии (горизонтальный подъём, запрет растирания и горячей воды).</div>";
    }
};


const _prevCourseViewHmp = renderSkipperCourseView;
renderSkipperCourseView = function () {
    _prevCourseViewHmp();
    const box = document.getElementById("ce-content-box");
    const grid = box && box.firstElementChild;
    if (grid && !grid.dataset.hmpAdded) {
        grid.dataset.hmpAdded = "1";
        grid.innerHTML += "<div class='rrs-box'><b>8. Якорная стоянка (ХМП, 13 с.):</b><br>Оптимальная глубина 3–15 м, длина цепи 4–6 глубин (подсечка грунта на 2 глубинах), стояночный жвака-галс, том-буй, сигналы (чёрный шар / белый огонь), постановка на реке (становой + верповый якоря) и уход в море при навальном ветре.</div>";
    }
};
