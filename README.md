# 浙江政务数据目录

[在线浏览](https://monica-423.github.io/zhejiang-data-catalog/) · [来源接口](https://hzdata.coze.site/api/tables?page=1&size=5)

这是一个可搜索的浙江政务数据资源目录演示。网页支持按资源名称、提供单位或资源编码搜索，按开放方式和提供单位筛选，并查看资源详情和下载目录 JSON。

## 本地运行

仓库使用原生 HTML、CSS 和 JavaScript。用 Python 3.9 或更新版本从仓库根目录启动静态服务器，然后打开 [本地网页](http://127.0.0.1:8000/)。

~~~sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
~~~

## 更新目录

~~~sh
python scripts/snapshot.py fetch --cache .cache/pages --output data/catalog-full.json
python scripts/snapshot.py export --input data/catalog-full.json --output docs/data/catalog.json
~~~

采集脚本每页读取 100 项，核对每页条数、接口报告的总数和资源标识组合。缓存用于续跑同一次采集。更新到新快照时，请指定一个新的缓存目录。导出脚本规整空白字符，保留资源名称、编码、提供单位、地区、数据类型、开放方式和标注的数据行数。部署来源为 GitHub Pages 的 `main` 分支下的 `/docs`。

## 数据范围

公开快照来自上述接口。每项是目录元数据，例如资源名称和表的标注行数。访问或使用业务原表时，适用源目录的开放条件。仓库的 MIT 许可适用于项目代码。
