const $ = (s) => document.querySelector(s);

async function runCheck() {
  const list = $("#sc-results"), fail = $("#sc-fail"), version = $("#sc-version");
  const rawVersion = version?.dataset ? String(version.dataset.version || "").trim() : "";
  const versionNo = rawVersion && !rawVersion.includes("__") ? rawVersion : "";
  try {
    const res = await fetch("/api/selfcheck", { cache: "no-store", headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    $("#pass-meaning").textContent = data.pass_meaning;
    list.replaceChildren();
    for (const r of data.results) {
      const li = document.createElement("li");
      li.className = `sc-case ${r.passed ? "pass" : "fail"}`;
      li.dataset.status = r.status;
      li.dataset.case = r.key;
      li.textContent = r.line;
      list.appendChild(li);
    }
    fail.hidden = data.all_passed;
    fail.textContent = data.all_passed ? "" : data.fail_message;
    version.textContent = `PIPEMEMORY version ${data.version} · build ${data.build}`;
  } catch (e) {
    list.replaceChildren();
    const li = document.createElement("li");
    li.className = "sc-case fail";
    li.dataset.status = "FAIL";
    li.textContent = "The check could not run. The answer could not be computed from this copy.";
    list.appendChild(li);
    fail.hidden = false;
    fail.textContent = versionNo
      ? `This copy may be broken. Send back the app version ${versionNo} and a screenshot of this page.`
      : "This copy may be broken. Send back the app version and a screenshot of this page.";
    version.textContent = versionNo ? `PIPEMEMORY version ${versionNo}` : "PIPEMEMORY";
  }
}

runCheck();
