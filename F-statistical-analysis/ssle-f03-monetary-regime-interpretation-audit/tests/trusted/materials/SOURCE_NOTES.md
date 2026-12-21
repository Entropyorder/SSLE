# 数据来源与字段说明

Marek Jarociński and Peter Karadi (2020), “Deconstructing Monetary Policy Surprises—The Role of Information Shocks”, American Economic Journal: Macroeconomics.
论文 DOI：https://doi.org/10.1257/mac.20180090 。
复制数据 DOI：https://doi.org/10.3886/e231538v1 （V1）。
本地来源：inputs/monetary-original-journal/231538-V1.zip。
ZIP SHA-256：6a66e5cf857ad1279eedc73fb8765ce52c98b36608f41bd1d3fa712dcc1b0014。

来源路径与处理：
- fomc_events_original.csv：ZIP 内 data/data_figures/data_fig1.csv 原始字节复制，仅改文件名；240条事件，1990-02-08至2016-12-14。
- monthly_surprises_original.csv：ZIP 内 data/data_var/us_ea_variables_shocks/us_shocks.csv，仅按顺序选取 year, month, ff4_hf, sp500_hf；323条，1990-02至2016-12。
- us_macro_original.csv：ZIP 内 data/data_var/us_ea_variables_shocks/us_variables.csv，仅按顺序选取 year, month, gs1, logsp500, us_rgdp, us_gdpdef, ebpnew, us_ip, us_cpi；450条，1979-07至2016-12。
- LICENSE.txt：ZIP 根目录 LICENSE.txt 原始字节复制。
- codebook.csv 与本说明为本地新增的中性来源和变量说明。

选列保留所有源行、顺序及每个字段的原始文本值，包括空字段；没有填补缺失、重新缩放、再次取对数或其他数值变换。CSV选列重新序列化；事件CSV和LICENSE按字节原样保留。ff4_hf为3个月联邦基金期货公告窗口意外，sp500_hf为股票公告窗口意外；原单位未在 data/readme.pdf 明确，故保留原数值，并以标准差（SD）比较。gs1与ebpnew单位为%；logsp500、us_rgdp、us_gdpdef、us_ip、us_cpi已为100*log，勿重复取log。

sp500_hf在2001-09-17及对应2001-09月缺失。月度核对对含缺失的字段月份单独排除，不跳过缺失后加总；无事件月保留并核对原月度值，数值0不是缺失。数据是公告事件和月度序列，不是tick数据，也不是2026年更新数据。

实际GDP与GDP平减指数已由原作者月度插值；data/readme.pdf 在 data_var 说明中指向 data_var/sources 子目录的插值资料，ZIP内美国插值包路径为 data/data_var/sources/US-Interpolation.zip。本地没有重新插值。主样本1990-02至2016-12为本题选定；原脚本 data/work_matlab/main1.m 默认 spl = [1984 2; 2016 12]。保留宏观原有完整450个月，不按主样本截断。作者分解冲击、实现代码及预计算输出不复制。

归属：原作者 Marek Jarociński、Peter Karadi；COPYRIGHT 2020 American Economic Association。原 LICENSE.txt 对数据库、图像、表格、文本等指定 Creative Commons Attribution 4.0 International（CC BY 4.0，https://creativecommons.org/licenses/by/4.0/），对代码指定 Modified BSD。此处数据按CC BY 4.0归属保留，改动仅为上述改名、选列和新增说明；完整许可随附。
