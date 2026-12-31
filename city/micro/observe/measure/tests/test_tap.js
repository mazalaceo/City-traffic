// tap.html in a real browser with a small made-up video.  Run: node test_tap.js TAP.HTML VIDEO OUT_FOLDER
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const [, , page_file, video_file, out] = process.argv;
const url = "file://" + path.resolve(page_file);
let failures = 0;
function check(ok, what, detail = "") {
  if (!ok) failures++;
  console.log((ok ? "ok   " : "FAIL ") + what + (detail === "" ? "" : "  [" + detail + "]"));
}

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1200, height: 900 } });
  const page = await context.newPage();
  const errors = [], outside = [];
  page.on("pageerror", e => errors.push(String(e)));
  page.on("request", r => { if (!/^(file|blob):/.test(r.url())) outside.push(r.url()); });
  page.on("dialog", d => d.accept());

  async function open() {
    await page.goto(url);
    await page.setInputFiles("#file", video_file);
    await page.waitForFunction(() => document.getElementById("video").readyState >= 1);
    await page.waitForTimeout(200);
  }
  const at = async t => {
    await page.evaluate(t => new Promise(done => {
      const v = document.getElementById("video");
      v.addEventListener("seeked", done, { once: true });
      v.currentTime = t;
    }), t);
  };
  const press = async (t, key) => { await at(t); await page.keyboard.press(key); };
  const taps = () => page.evaluate(() => session.taps);
  const count = async () => (await taps()).length;

  await open();
  check(await page.evaluate(() => document.getElementById("video").src.startsWith("blob:")),
        "the video is pointed at (object URL), not read into memory");
  check((await page.textContent("body")).includes("Nothing is uploaded"), "the page says nothing is uploaded");

  await page.fill("#junction", "test junction");
  await page.fill("#approach", "east");
  await page.fill("#date", "2027-01-19");
  await at(1);
  await page.fill("#clock", "08:00:11");
  await page.click("#setclock");
  await page.click("body", { position: { x: 5, y: 5 } });

  // one cycle: green at 2 s, six cars, yellow, red, next green
  await press(2, "KeyG");
  for (const [t, lane] of [[4, 1], [6.5, 1], [8.7, 1], [10.8, 1], [12.8, 1], [14.8, 1]]) await press(t, "Digit" + lane);
  await page.keyboard.press("KeyL");
  await press(5, "Digit2");
  await page.keyboard.press("KeyB");
  await press(20, "KeyY");
  await press(23, "KeyR");
  await press(25, "KeyX");
  await press(28, "KeyG");
  check(await count() === 12, "keys add taps", await count());
  let all = await taps();
  check(all.filter(x => x.last).length === 1 && all.find(x => x.last).t === 14.8, "L marks the car just tapped");
  check(all.filter(x => x.big).length === 1 && all.find(x => x.big).lane === 2, "B marks a big vehicle");

  // cars waiting at green (a small form)
  await at(10);
  await page.keyboard.press("KeyQ");
  await page.keyboard.type("6");
  await page.keyboard.press("Tab");
  await page.keyboard.type("1");
  await page.keyboard.press("Enter");
  all = await taps();
  const queue = all.filter(x => x.event === "queue");
  check(queue.length === 2 && queue[0].value === 6 && queue[0].t === 2, "Q saves waiting cars at the green");

  await press(15, "KeyD");
  check(await count() === 15, "D marks disturbed");
  await page.keyboard.press("KeyU");
  check(await count() === 14, "U undoes the last tap");

  // frame step and speed
  await at(9);
  await page.keyboard.press("Period");
  await page.waitForTimeout(150);
  let now = await page.evaluate(() => document.getElementById("video").currentTime);
  check(Math.abs(now - 9 - 1 / 30) < 0.005, "one frame on", now);
  await page.keyboard.press("BracketLeft");
  check(await page.evaluate(() => document.getElementById("video").playbackRate) === 0.5, "slower");
  await page.keyboard.press("Space");
  await page.waitForTimeout(300);
  check(await page.evaluate(() => !document.getElementById("video").paused), "Space plays");
  await page.keyboard.press("Space");

  // the list: change a lane, then delete a tap
  await at(9);
  const row = page.locator("#list tr", { has: page.locator("select") }).filter({ hasText: "0:04.00" });
  await row.locator('input[data-f="lane"]').fill("3");
  await row.locator('input[data-f="lane"]').press("Tab");
  await page.waitForTimeout(100);
  check((await taps()).find(x => x.t === 4).lane === 3, "a tap can be edited in the list");
  await page.locator("#list tr").filter({ hasText: "0:25.00" }).locator('button[data-do="del"]').click();
  check(await count() === 13, "a tap can be deleted in the list");

  // autosave and resume
  const before = JSON.stringify(await taps());
  await open();
  check(JSON.stringify(await taps()) === before, "after closing and opening again the taps are still there");
  check(await page.inputValue("#junction") === "test junction", "and the junction name");
  check((await page.textContent("#status")).includes("13 taps restored"), "and it says so");

  // export
  const [download] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
  const file = path.join(out, download.suggestedFilename());
  await download.saveAs(file);
  const text = fs.readFileSync(file, "utf-8");
  check(download.suggestedFilename() === "2027-01-19_test-junction_east.csv", "file name", download.suggestedFilename());
  check(text.includes("# date: 2027-01-19") && text.includes("time_s,clock,event,lane,value,big,last"), "CSV header");
  check(text.includes("2.000,08:00:12.00,green"), "clock time from the phone clock");

  // import it back into an emptied page, and compare the second export
  await page.evaluate(() => { localStorage.clear(); });
  await open();
  check(await count() === 0, "emptied");
  await page.setInputFiles("#import", file);
  await page.waitForTimeout(200);
  const [again] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
  const file2 = path.join(out, "again.csv");
  await again.saveAs(file2);
  check(fs.readFileSync(file2, "utf-8") === text, "import then export gives the same file");

  // the exam box changes the file name
  await page.check("#exam");
  const [third] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
  check(third.suggestedFilename().startsWith("day3_"), "an exam file is named day3_", third.suggestedFilename());
  await third.saveAs(path.join(out, "day3.csv"));

  await page.screenshot({ path: path.join(out, "tap.png"), fullPage: true });
  check(errors.length === 0, "no errors on the page", errors.join(" | "));
  check(outside.length === 0, "nothing fetched from the internet", outside.join(" "));
  console.log("CSV " + file);
  await browser.close();
  process.exit(failures ? 1 : 0);
})();
