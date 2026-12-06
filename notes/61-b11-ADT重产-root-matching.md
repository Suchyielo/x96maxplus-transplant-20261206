# notes/61 b11 用 ADT 重产：/chosen/root-matching

> 用途：WP12c-5（notes/60 §2）所需的带 root-matching 的 ADT 的
> 产地与验证记录。2026-12-02 晚 Muse 本地完成。

## 产线
- 生成器 = `work/probeF/make_adt.py`（我方照上游 devicetree.py
  契约的复刻版，确定性 random-seed）的变体
  `work/b11/make_adt_b11.py`，两处改动：
  1. BOARD 的 payload.adt 加
     `root_match_volume_uuid = 04769D26-2CA0-4825-B443-E2E5F88300F2`
     （与上游 make-adt 的配置键同名同位：payload.adt.*）。
  2. chosen 组装中照上游 devicetree.py:355-358 逐字形状加
     root-matching 发射块（UUID 经 uuid.UUID 规范化大写）。
- 输入与现行 ADT 完全相同：`work/probeF/hardware.dtb` +
  unique-chip-id（work/b11 下有副本）。

## 验证（防自证：先复现、再独立比对）
1. **复现门**：未改动的原生成器在同输入上重跑，产物与现行
   `work/probeF/kernel.macho.adt` **逐字节相同**
   （13,000 B，sha256 82eb7743…8919）——产线与输入无漂移。
2. **独立比对**：自写 ADT 解析器（不共用生成器代码）把新旧
   两份 ADT 全量展开为路径→属性字节映射：**新增恰一处**
   `/chosen/root-matching`，无删除、无改动；该属性经
   plistlib 解析（与上游 check-original-apfs-root-checkpoints.py
   同法）得 `{IOProviderClass: IOMedia, IOPropertyMatch:
   {UUID: 04769D26-2CA0-4825-B443-E2E5F88300F2}}`。

## 产物
- `work/b11/kernel.macho.adt`：13,208 B，
  sha256 `235c993884d9e5de91fc0049d256e67b76e7bcade18678bc34fa17383ba34144`。
- b11 套件的 payload 制作须以 `--adt-file work/b11/kernel.macho.adt`
  传入；套件验证器的 ADT pin 相应换为上值（生成时断言）。
