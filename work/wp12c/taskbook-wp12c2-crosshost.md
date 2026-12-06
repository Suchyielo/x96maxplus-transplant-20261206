# WP12c-2 跨主机复核任务书：lingling 侧重建 userdata 镜像

目的：Muse 本地已用同一制作器生成全量 userdata 镜像并
通过独立验证（notes/56）。本轮在 lingling 上从本地 IPSW
独立重建，整图 sha256 必须与 Muse 侧逐字相同——跨主机
复得同一哈希，镜像内容才算定案。本轮纯文件工作：不上
盒、不写卡、不改任何源码与 board.toml。

材料（Muse 已送达 `D:\caogao\wp9\` 并验远端哈希）：

| 文件 | sha256 |
|---|---|
| make_userdata.py | 979f58d239f48358b0b5f7e92c305af166e126cb765ff63720e03967dfc475a2 |
| verify_userdata.py | 171102d140786f0769b56dab71ca1a6f22bd147cc7787e746a06739fb9ac0991 |
| decode_os.py | c21dc182d51e375567ee3f9a34bf27acd65eda9a9a0468e6d503c82344dab960 |

## 前置门（不过即停手报告，不往下走）
1. IPSW 在位：`D:\caogao\ipsw\` 下有
   iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw（6,835,124,840 B，
   sha256 `c84ad24b…a1451`，验全哈希）。不在位或哈希不符
   → 报告缺什么，停手。
2. D 盘可用空间 ≥ 25 GB（要放 os.raw ≈6.1 GB、sysos
   ≈3.3 GB、成品 ≈9.4 GB）。不足 → 报告实数，停手。

## 步骤
1. 从 IPSW 取两件原料（工作目录 `D:\caogao\wp12c2\`）：
   - SystemOS：成员 `044-76034-038.dmg`（zip 内 DEFLATE）
     解出即裸 APFS 容器，存 `sysos.raw`；应为
     3,303,014,400 B，sha256
     `b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f`。
   - OS：成员 `044-76040-038.dmg`（zip 内 STORED）是
     UDIF，用 decode_os.py 解码为 `os.raw`；应为
     6,077,580,800 B，sha256
     `e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2`。
   两件原料哈希任一不符 → 停手报告（附实测值）。
2. 运行 make_userdata.py（参数见其文件头；输入为上面
   两件原料，输出 `D:\caogao\wp12c2\userdata.img`）。
3. 运行 verify_userdata.py 验成品：须全 PASS（Muse 侧
   为 43/43）。
4. **跨主机定案门**：成品整图 sha256 必须逐字等于
   `fd43ee7035ce185ce4215ac93fdc006fd784a54b3b7442e21457c226cbe03093`
   （9,382,658,048 B）。不等 → 停手报告附实测哈希，不
   自行排查改作器。

## 报告
追加 `D:\caogao\wp9\wp9-说明.txt`（前段逐字节保留）：
前置门两项实数、两件原料的字节数与哈希、制作器与验
证器输出摘要、成品字节数与整图哈希、对定案门的判定。
