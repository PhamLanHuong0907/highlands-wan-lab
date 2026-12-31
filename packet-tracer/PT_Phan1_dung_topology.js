/*
 * PT_Phan1_dung_topology.js
 * Tự dựng topology Phần 1 (thiết bị, module, 52 sợi cáp) trong Cisco Packet Tracer 9.0.1.
 * Căn cứ: "Huong_dan_Phan1_Dung_topology.md" (C3_C4 Phụ lục A).
 *
 * Cách chạy: xem Mục 6 của file hướng dẫn Phần 1. Dán vào một file mới trong tab
 * Script Engine rồi bấm "Run File" (không cần Start).
 * Nhật ký chạy: Extensions → Scripting → Edit File Script Module → Script Engine → Debug.
 *
 * An toàn: script chỉ chạy khi file .pkt đang TRỐNG (0 thiết bị). Mở lại file đã có
 * thiết bị thì script tự bỏ qua, không tạo trùng.
 */

// ---- Mã kiểu cáp (CONNECT_TYPES, theo LogicalWorkspace.createLink) ----
var STRAIGHT = 8100, CROSS = 8101;

// ---- Mã loại thiết bị (DeviceType). Tài liệu API có hai bảng mã lệch nhau,
// ---- nên mỗi model thử lần lượt các mã và kiểm tra lại bằng getModel().
var T = {
  router:   [0],
  sw2960:   [1],
  sw3560:   [16],
  sw3650:   [17, 16],
  pc:       [8],
  server:   [9],
  printer:  [10],
  ap:       [7],
  laptop:   [18, 17],
  phone:    [21, 20]
};

// ---- Danh sách thiết bị: [tên, model, loại, x, y] ----
var DEVICES = [
  // Trụ sở
  ["CORE1", "3650-24PS", "sw3650", 250, 300],
  ["CORE2", "3650-24PS", "sw3650", 450, 300],
  ["DIST1", "3560-24PS", "sw3560", 250, 450],
  ["DIST2", "3560-24PS", "sw3560", 450, 450],
  ["ACC1", "2960-24TT", "sw2960", 200, 600],
  ["ACC2", "2960-24TT", "sw2960", 500, 600],
  ["SRV-SW", "2960-24TT", "sw2960", 80, 300],
  ["EDGE1", "2911", "router", 250, 150],
  ["EDGE2", "2911", "router", 450, 150],
  ["Server 1", "Server-PT", "server", 0, 150],
  ["Server 2", "Server-PT", "server", 0, 230],
  ["Server 3", "Server-PT", "server", 0, 310],
  ["Server 4", "Server-PT", "server", 0, 390],
  ["Server 5", "Server-PT", "server", 0, 470],
  ["PC-NV1", "PC-PT", "pc", 80, 750],
  ["PC-NV2", "PC-PT", "pc", 160, 750],
  ["AP-NOIBO", "AccessPoint-PT", "ap", 240, 750],
  ["AP-KHACH", "AccessPoint-PT", "ap", 320, 750],
  ["LAPTOP-NV", "Laptop-PT", "laptop", 240, 850],
  ["PHONE-KHACH-TS", "SMARTPHONE-PT", "phone", 320, 850],
  ["CAM-TS1", "PC-PT", "pc", 450, 750],
  ["NVR-TS", "PC-PT", "pc", 530, 750],
  ["PC-IT", "PC-PT", "pc", 610, 750],
  // Internet
  ["INTERNET", "Router-PT-Empty", "router", 700, 50],
  ["SAAS", "Server-PT", "server", 700, -80],
  // CH-HN001
  ["CH-HN001", "1941", "router", 950, 100],
  ["SW-HN001", "2960-24TT", "sw2960", 950, 230],
  ["POS-HN001", "PC-PT", "pc", 800, 370],
  ["PRINTER-HN001", "Printer-PT", "printer", 870, 370],
  ["KDS1-HN001", "PC-PT", "pc", 940, 370],
  ["KDS2-HN001", "PC-PT", "pc", 1010, 370],
  ["EDC-HN001", "PC-PT", "pc", 1080, 370],
  ["LAPTOP-HN001", "Laptop-PT", "laptop", 800, 470],
  ["CAM1-HN001", "PC-PT", "pc", 870, 470],
  ["NVR-HN001", "PC-PT", "pc", 940, 470],
  ["AP-HN001", "AccessPoint-PT", "ap", 1080, 470],
  ["PHONE1-HN001", "SMARTPHONE-PT", "phone", 1040, 570],
  ["PHONE2-HN001", "SMARTPHONE-PT", "phone", 1120, 570],
  // CH-DN001
  ["CH-DN001", "1941", "router", 1250, 100],
  ["SW-DN001", "2960-24TT", "sw2960", 1250, 230],
  ["POS-DN001", "PC-PT", "pc", 1200, 370],
  ["LAPTOP-DN001", "Laptop-PT", "laptop", 1300, 370],
  // CH-HCM001
  ["CH-HCM001", "1941", "router", 1500, 100],
  ["SW-HCM001", "2960-24TT", "sw2960", 1500, 230],
  ["POS-HCM001", "PC-PT", "pc", 1450, 370],
  ["LAPTOP-HCM001", "Laptop-PT", "laptop", 1550, 370]
];

// ---- Danh sách cáp: [thiết bị A, cổng A, thiết bị B, cổng B, kiểu cáp] ----
var G = "GigabitEthernet", F = "FastEthernet";
var LINKS = [
  // 4.1 Trụ sở và Internet
  ["CORE1", G+"1/0/1", "CORE2", G+"1/0/1", CROSS],
  ["CORE1", G+"1/0/2", "CORE2", G+"1/0/2", CROSS],
  ["CORE1", G+"1/0/3", "DIST1", G+"0/1", CROSS],
  ["CORE1", G+"1/0/4", "DIST2", G+"0/1", CROSS],
  ["CORE2", G+"1/0/3", "DIST1", G+"0/2", CROSS],
  ["CORE2", G+"1/0/4", "DIST2", G+"0/2", CROSS],
  ["CORE1", G+"1/0/5", "EDGE1", G+"0/1", STRAIGHT],
  ["CORE2", G+"1/0/5", "EDGE2", G+"0/1", STRAIGHT],
  ["CORE1", G+"1/0/6", "EDGE2", G+"0/2", STRAIGHT],
  ["CORE2", G+"1/0/6", "EDGE1", G+"0/2", STRAIGHT],
  ["CORE1", G+"1/0/7", "SRV-SW", G+"0/1", CROSS],
  ["CORE2", G+"1/0/7", "SRV-SW", G+"0/2", CROSS],
  ["DIST1", F+"0/23", "DIST2", F+"0/23", CROSS],
  ["DIST1", F+"0/24", "DIST2", F+"0/24", CROSS],
  ["DIST1", F+"0/1", "ACC1", G+"0/1", CROSS],
  ["DIST2", F+"0/1", "ACC1", G+"0/2", CROSS],
  ["DIST1", F+"0/2", "ACC2", G+"0/1", CROSS],
  ["DIST2", F+"0/2", "ACC2", G+"0/2", CROSS],
  ["ACC1", F+"0/1", "PC-NV1", F+"0", STRAIGHT],
  ["ACC1", F+"0/2", "PC-NV2", F+"0", STRAIGHT],
  ["ACC1", F+"0/21", "AP-NOIBO", "Port 0", STRAIGHT],
  ["ACC1", F+"0/22", "AP-KHACH", "Port 0", STRAIGHT],
  ["ACC2", F+"0/1", "CAM-TS1", F+"0", STRAIGHT],
  ["ACC2", F+"0/11", "NVR-TS", F+"0", STRAIGHT],
  ["ACC2", F+"0/12", "PC-IT", F+"0", STRAIGHT],
  ["SRV-SW", F+"0/1", "Server 1", F+"0", STRAIGHT],
  ["SRV-SW", F+"0/2", "Server 2", F+"0", STRAIGHT],
  ["SRV-SW", F+"0/3", "Server 3", F+"0", STRAIGHT],
  ["SRV-SW", F+"0/4", "Server 4", F+"0", STRAIGHT],
  ["SRV-SW", F+"0/5", "Server 5", F+"0", STRAIGHT],
  ["EDGE1", G+"0/0", "INTERNET", G+"0/0", CROSS],
  ["EDGE2", G+"0/0", "INTERNET", G+"1/0", CROSS],
  ["CH-HN001", G+"0/0", "INTERNET", G+"2/0", CROSS],
  ["CH-DN001", G+"0/0", "INTERNET", G+"3/0", CROSS],
  ["CH-HCM001", G+"0/0", "INTERNET", G+"4/0", CROSS],
  ["SAAS", F+"0", "INTERNET", G+"5/0", CROSS],
  // 4.2 CH-HN001
  ["CH-HN001", G+"0/1", "SW-HN001", G+"0/1", STRAIGHT],
  ["SW-HN001", F+"0/1", "POS-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/2", "PRINTER-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/5", "KDS1-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/6", "KDS2-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/7", "EDC-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/8", "LAPTOP-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/9", "CAM1-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/12", "NVR-HN001", F+"0", STRAIGHT],
  ["SW-HN001", F+"0/13", "AP-HN001", "Port 0", STRAIGHT],
  // 4.3 CH-DN001, CH-HCM001
  ["CH-DN001", G+"0/1", "SW-DN001", G+"0/1", STRAIGHT],
  ["SW-DN001", F+"0/1", "POS-DN001", F+"0", STRAIGHT],
  ["SW-DN001", F+"0/8", "LAPTOP-DN001", F+"0", STRAIGHT],
  ["CH-HCM001", G+"0/1", "SW-HCM001", G+"0/1", STRAIGHT],
  ["SW-HCM001", F+"0/1", "POS-HCM001", F+"0", STRAIGHT],
  ["SW-HCM001", F+"0/8", "LAPTOP-HCM001", F+"0", STRAIGHT]
];

var lw, net, errors = [];

function log(s) { dprint(s); }
function fail(s) { errors.push(s); dprint("LỖI: " + s); }

// Thêm một thiết bị, thử từng mã loại, kiểm tra model rồi đặt tên.
function addOne(d) {
  var name = d[0], model = d[1], types = T[d[2]];
  for (var i = 0; i < types.length; i++) {
    var auto = "";
    try { auto = lw.addDevice(types[i], model, d[3], d[4]); } catch (e) { auto = ""; }
    if (!auto) continue;
    var dev = net.getDevice(auto);
    if (dev && String(dev.getModel()).toLowerCase() === model.toLowerCase()) {
      dev.setName(name);
      return dev;
    }
    lw.removeDevice(auto); // sai loại: xóa và thử mã tiếp theo
  }
  fail("Không thêm được " + name + " (model " + model + ")");
  return null;
}

// Lắp module vào khe trống đầu tiên chấp nhận nó.
function insertModule(dev, moduleName, fromSlot) {
  var root = dev.getRootModule();
  for (var i = fromSlot || 0; i < root.getSlotCount(); i++) {
    try { if (root.addModuleAt(moduleName, i)) return i; } catch (e) {}
  }
  return -1;
}

function doModules() {
  // CORE1, CORE2: nguồn AC
  ["CORE1", "CORE2"].forEach(function (n) {
    var dev = net.getDevice(n);
    if (!dev) return;
    dev.setPower(false);
    if (insertModule(dev, "AC-POWER-SUPPLY", 0) < 0) fail(n + ": chưa lắp được AC-POWER-SUPPLY, hãy lắp tay");
    dev.setPower(true);
  });

  // INTERNET: 6 × PT-ROUTER-NM-1CGE vào khe 0..5
  var inet = net.getDevice("INTERNET");
  if (inet) {
    inet.setPower(false);
    var root = inet.getRootModule();
    for (var s = 0; s < 6; s++) {
      var ok = false;
      try { ok = root.addModuleAt("PT-ROUTER-NM-1CGE", s); } catch (e) {}
      if (!ok) fail("INTERNET: chưa lắp được PT-ROUTER-NM-1CGE vào khe " + s);
    }
    inet.setPower(true);
  }

  // LAPTOP-NV: thay card dây bằng WPC300N
  var lap = net.getDevice("LAPTOP-NV");
  if (lap) {
    lap.setPower(false);
    var r = lap.getRootModule(), done = false;
    for (var i = 0; i < r.getSlotCount() && !done; i++) {
      if (r.getSlotTypeAt(i) !== 9) continue; // 9 = ePtLaptopModule
      try {
        r.removeModuleAt(i);
        if (r.addModuleAt("WPC300N", i)) done = true;
        else r.addModuleAt("PT-LAPTOP-NM-1CFE", i); // trả lại card cũ nếu khe này không nhận
      } catch (e) {}
    }
    if (!done) fail("LAPTOP-NV: chưa thay được WPC300N, hãy thay tay");
    lap.setPower(true);
  }
}

function doLinks() {
  var ok = 0;
  LINKS.forEach(function (l) {
    var res = false;
    try { res = lw.createLink(l[0], l[1], l[2], l[3], l[4]); } catch (e) { res = false; }
    if (res) ok++;
    else fail("Không nối được " + l[0] + " " + l[1] + " ↔ " + l[2] + " " + l[3]);
  });
  return ok;
}

function buildTopology() {
  lw = ipc.appWindow().getActiveWorkspace().getLogicalWorkspace();
  net = ipc.network();

  if (net.getDeviceCount() > 0) {
    log("File đã có " + net.getDeviceCount() + " thiết bị. Script bỏ qua để tránh tạo trùng.");
    return;
  }

  log("Bắt đầu: " + DEVICES.length + " thiết bị, " + LINKS.length + " sợi cáp.");
  var added = 0;
  DEVICES.forEach(function (d) { if (addOne(d)) added++; });
  log("Đã thêm " + added + "/" + DEVICES.length + " thiết bị.");

  doModules();
  log("Đã lắp module.");

  // Chờ thiết bị khởi động lại sau khi bật nguồn rồi mới nối dây.
  setTimeout(function () {
    var ok = doLinks();
    log("Đã nối " + ok + "/" + LINKS.length + " sợi cáp.");
    log(errors.length ? ("Còn " + errors.length + " lỗi, xem các dòng LỖI ở trên.") : "HOÀN TẤT, không có lỗi.");
  }, 3000);
}

// Chạy ngay khi file được nạp (nút "Run File"), và cả khi module Start (qua main()).
// Cờ _daChay bảo đảm chỉ dựng một lần.
var _daChay = false;
function chay() {
  if (_daChay) return;
  _daChay = true;
  try { buildTopology(); } catch (e) { dprint("LỖI buildTopology: " + e); }
}

var _mainGoc = (typeof main === "function") ? main : null;
main = function () {
  if (_mainGoc) { try { _mainGoc(); } catch (e) { dprint("main() gốc báo lỗi: " + e); } }
  chay();
};
if (typeof cleanUp !== "function") { cleanUp = function () {}; }

chay();
