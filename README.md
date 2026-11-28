# 设备租赁退场缺件复核

附件序列号和开封箱按退场单核对，押金争议与拆箱清点分别处理。 工作台面向设备租赁仓交接员，处理退场清点单和排入拆箱清点。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18212`。按分区筛选，点选记录可展开四项实测、修订链和模型的局部响应。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m returnrental.cli evidence
docker compose exec -T app python -m returnrental.cli compare --capacity 0
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)
