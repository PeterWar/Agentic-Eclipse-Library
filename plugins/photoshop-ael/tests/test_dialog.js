// MIT License, Copyright (c) 2026 Pere Guerra Serra
// Exercise the real dialog callbacks without opening a native window. Run with Node.js.
// Optionally pass the photoshop-ael folder of a built package.
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const plugin = process.argv[2] || path.join(__dirname, "..");
const source = ["AELPhotoshopCore.jsx", "AELPhotoshopDialog.jsx"]
    .map(name => fs.readFileSync(path.join(plugin, name), "utf8")).join("\n");
const formats = ["cr2", "cr3", "nef", "arw", "dng", "raf", "orf", "rw2"];
for (const windows of [true, false]) {
    const buttons = [], filters = [], files = new Set(), env = {};
    function Folder(name) {
        if (!(this instanceof Folder)) return new Folder(name);
        this.fsName = name;
        this.getFiles = () => [];
    }
    function File(name) {
        this.name = name.split(/[\\/]/).pop();
        this.fsName = name.replace(/\\/g, "/");
        this.exists = files.has(this.fsName);
        this.parent = new Folder(path.dirname(name));
    }
    File.fs = windows ? "Windows" : "Macintosh";
    const context = vm.createContext({ File, Folder, $: { fileName: "connector/core.jsx",
        os: windows ? "Windows 11" : "Macintosh", getenv: key => env[key] || "" } });
    const samples = formats.map((ext, i) => new File("a b/" + i + "." + (i % 2 ? ext.toUpperCase() : ext)));
    samples.push(new File("a b/DSC00790.ArW"));
    const extra = [new File("preview.jpg"), new File("wrong.ARW.xmp"), new File("ARW"), new Folder("folder.arw")];
    File.openDialog = (prompt, filter, multi) => {
        assert.equal(multi, true);
        if (windows) {
            assert.equal(typeof filter, "string", "Windows needs a wildcard string");
            const [label, masks] = filter.split(",")[0].split(":");
            assert.match(label, /raw/i);
            assert.deepEqual(masks.toLowerCase().split(";").sort(), formats.map(s => "*." + s).sort());
        } else {
            assert.equal(typeof filter, "function");
            for (const f of samples) assert.ok(filter(f));
            for (const f of extra.slice(0, 3)) assert.ok(!filter(f));
            assert.ok(filter(extra[3]));
        }
        filters.push(filter);
        if (filters.length === 2) return null;  // Cancel must preserve the first selection.
        if (filters.length === 3) return samples[3];  // a single File instead of an array
        const batch = vm.runInContext("[]", context);
        batch.push(...samples, ...extra);
        return batch;
    };
    function Window(kind, title) {
        this.preferredSize = {};
        this.add = function (type, bounds, text) { return new Window(type, text); };
        this.addEventListener = () => {};
        this.close = n => { this.code = n; };
        if (kind === "button") buttons.push({ text: title, control: this });
        this.show = () => {
            const choose = buttons.filter(b => b.text === "Choose…");
            assert.equal(choose.length, 3);
            for (const i of [0, 0, 1, 2]) choose[i].control.onClick();
            buttons.find(b => b.text === "Make the image").control.onClick();
            return this.code;
        };
    }
    context.Window = Window;
    vm.runInContext(source, context);
    const core = context.AELPhotoshop;
    core.saveOutput = () => {};
    const answer = context.AELPhotoshopDialog();
    assert.equal(filters.length, 4);
    assert.deepEqual(Array.from(answer.raw), samples.map(f => f.fsName));
    assert.deepEqual(Array.from(answer.darks), [samples[3].fsName]);
    assert.deepEqual(Array.from(answer.flats), samples.map(f => f.fsName));
    if (windows) {
        const chosen = "C:/Program Files/Python/python.exe", home = "D:/Home/Test";
        Object.assign(env, { USERPROFILE: home, AEL_PYTHON: '"' + chosen + '"',
            PATH: 'C:/Program Files/Python;C:\\Env;.;C:\\Microsoft\\WindowsApps' });
        files.add(chosen).add("C:/Env/python.exe").add("C:/Microsoft/WindowsApps/python.exe");
        files.add(home + "/.venv/Scripts/python.exe");
        assert.deepEqual(Array.from(core.pythonCandidates("")), [chosen, "C:/Env/python.exe", home + "/.venv/Scripts/python.exe"]);
        const helper = "C:\\AEL Folder\\python\\ael_windows.py", root = "C:\\Temp\\AEL PS 1";
        for (const async of [true, false]) {
            const cmd = core.windowsCommand(chosen, helper, root, async);
            assert.equal(cmd, 'cmd.exe /d /v:off /s /c ""' + chosen + '" -E -B "' + helper + '" ' +
                (async ? "start" : "sync") + ' "' + root + '""');
        }
        for (const bad of ["relative.exe", "C:/bad.bat", "C:/a%var%/python.exe", 'C:/"broken.exe', "C:/a&b/python.exe"])
            assert.throws(() => core.windowsCommand(bad, helper, root, false));
        console.log("Windows interpreter lookup, both launch modes and unsafe paths");
    }
    console.log(File.fs, "3 pickers, 8 extensions, mixed case, multiple and single, cancel, rejected non-RAW inputs");
}
