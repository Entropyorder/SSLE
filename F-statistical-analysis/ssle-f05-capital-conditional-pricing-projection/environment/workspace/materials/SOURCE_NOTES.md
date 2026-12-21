# 材料来源与转换

本题从既有本地公开材料准备。作者 ZIP `jofi12772-sup-0002-data.zip` 的 SHA256：`7f1085ae56f59def7d3ad24c740f41d02036d6571be19e90197e64eac9140ae5`。
仅从该 ZIP 提取 `data/Replication_Data.xlsx`，没有复制 ZIP、MAT、作者 MATLAB 代码或作者保存输出。工作簿未经编辑；论文及补充材料关联 DOI：https://doi.org/10.1111/jofi.12772 。
研究名义样本为 1963Q3–2013Q4，实际有效样本须结合变量、缺失、滞后和未来窗口重新确定。
工作簿 Description 记载季度变量覆盖 1963Q1–2013Q4、月度变量覆盖 1963-01–2013-12；实际 `25sizebm` 与 `longreversal` 首末月标识为 196307、201312，不能直接用总行数代替估计样本量。

- `Replication_Data.xlsx`
  来源：本地 `/Users/xueru.bai/Documents/Codex/2026-11-11/company-workspace/outputs/ssle-two-tasks/capital-share-evidence/environment/workspace/materials/jofi12772-sup-0002-data.zip` 内 `data/Replication_Data.xlsx`
  转换：仅提取该成员，保留成员字节
  样本/覆盖：完整保留工作簿；研究仅用所需组合和期限；有效样本由数据确定
  SHA256：`5b4f0cf917fbf644185102c6d70b00c1f75ad3a324306392756565d08536a01e`
- `original-working-paper-2018.pdf`
  来源：既有本地 `/Users/xueru.bai/Documents/Codex/2026-11-11/company-workspace/outputs/ssle-two-tasks/capital-share-evidence/environment/workspace/materials/original-working-paper-2018.pdf`；文献版本按原文件，未另行下载
  转换：逐字节复制
  样本/覆盖：文献全文，非观测样本；不据文件名推断所有版本内容相同
  SHA256：`da7b840017283b70aeb467bd1bd815c33743bdf0da546c3d5bccb2a9986af44e`
- `jofi12772-sup-0001-internetappendix.pdf`
  来源：既有本地 `/Users/xueru.bai/Documents/Codex/2026-11-11/company-workspace/outputs/ssle-two-tasks/capital-share-evidence/environment/workspace/materials/jofi12772-sup-0001-internetappendix.pdf`；文献版本按原文件，未另行下载
  转换：逐字节复制
  样本/覆盖：文献全文，非观测样本；不据文件名推断所有版本内容相同
  SHA256：`d2b4cb7c5ed3e8248736ed7360583d1ee4503b2aa767340cca5a232ed39196c1`
- `reappraisal-2021.pdf`
  来源：既有本地 `/Users/xueru.bai/Documents/Codex/2026-11-11/company-workspace/outputs/ssle-two-tasks/capital-share-evidence/environment/workspace/materials/reappraisal-2021.pdf`；文献版本按原文件，未另行下载
  转换：逐字节复制
  样本/覆盖：文献全文，非观测样本；不据文件名推断所有版本内容相同
  SHA256：`486c075dfe28a52e78c88dd70bf07464623359f48176f3010cc71e4ea5a52a05`

工作簿 sheet 尺寸（存储行/列，含表头与可能空单元格，不等于有效观测）：
- `Description`：22 行 × 1 列
- `MainVar`：205 行 × 13 列
- `25sizebm`：606 行 × 28 列
- `longreversal`：606 行 × 13 列
- `25sizeINV`：606 行 × 28 列
- `25sizeop`：606 行 × 28 列
- `All_portfolio`：209 行 × 207 列
