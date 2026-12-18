# 独立 holdout 封存（2026-12-17，远端 aiot22）

> 目的：P2-C1~C8 的候选选择全部在 seed 1307/2307/3307 上完成，存在过拟合风险。本封存用**未参与调参的新 seed 9307** 生成一份回归 holdout，只登记清单与哈希，**不运行评测、不看指标**，留待 promotion 前一次性使用。

## 1. 封存对象

| 项 | 值 |
|---|---|
| seed | `9307` |
| 生成器 | `validation/tools/build_validation_corpus.py`（sha256 `136fddaaaa340f4d...`） |
| 用例数 | 27（与 1307/2307/3307 同构） |
| 文件数 / 总字节 | 86 / 9,503,731 |
| `corpus.json` sha256 | `ef313acb85e4977d951ad58d73efffa7833b35fedda2cb7434e8a1c711db0ce6` |
| 目录树哈希（`sha256(sha256 path\n...)`） | `b43a784a6af08b048761644fb71213af170844a23ceb0719256defe3cf3b9646` |
| 存放位置 | 远端 `/work/aiot03/workbuddy/tmp/holdout-9307`（**不入仓**） |
| 仓内清单 | `docs/research/baselines/holdout-seal-20261217/manifest.json`（含 86 个文件的逐文件 sha256） |

## 2. 可复现性

同 seed 重新生成到 `holdout-9307-recheck`，86 个文件逐字节一致（`deterministic True`）。因此任何人可用生成器 + 清单复核，无需传输 9.5 MB 语料。

## 3. 使用规则

1. 在候选进入 promotion 评审前，**不得**对 `holdout-9307` 运行 `run_validation.py`，也不得用于调参/选型。
2. 首次使用必须一次性跑完整 27 例并记录完整报告 sha256；用后不得再改候选后重复使用。
3. 这是**合成生成器 holdout**，只能防“对三个开发 seed 过拟合”，**不能替代**真实设备 holdout（HIL/实机采集）。
4. 若某候选需要新的独立确认，应另取新 seed 重新封存，不复用本封存。

## 4. 证据绑定

| 文件 | sha256 |
|---|---|
| `manifest.json` | `4da5b2f24c8038c56e05667291068bc9e9de77e59bb86c5970199535d5c1cc0c` |
| `seal_holdout.py.txt` | `451a61745fd34cbd88b76f43f467f5638857880585707e0aa66dfbad7d25ea73` |

复现：

```sh
python3 validation/tools/build_validation_corpus.py --output /work/aiot03/workbuddy/tmp/holdout-9307 --seed 9307
# 将 seal_holdout.py.txt 复原为 .py 后运行，应得到同一 tree_sha256
```
