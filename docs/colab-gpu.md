# Chạy E6 trên Google Colab GPU

Các model Core của NSL-KDD và CICIDS-2017 đã được train sẵn ở seed 42–46.
Colab dùng để chạy phép đo E6 Stage 2, không train lại checkpoint. Runner
nạp đúng Core bundle, kiểm manifest và split receipt, so xác suất TabNet
với `test_proba.npy` đã lưu, rồi ghi GPU/runtime cùng fingerprint vào JSON.

## Runtime và bộ cài

Máy local không có CUDA. Colab CLI v0.8.1 đã cấp runtime **Tesla T4**; kiểm
tra bằng `colab status -s xaiids-e6` và `colab usage`. Python của runtime là
3.13.18, Torch `2.14.1+cu130`. Dependency nền có NumPy 2.4.6, pandas 2.2.3,
SciPy 1.16.3, scikit-learn 1.6.1, SHAP 0.54.1, LightGBM 4.6.0. Bổ sung
`lime==0.2.0.1`, `pytorch-tabnet==4.1.0` và `jedi`; `pip check` không còn
dependency lỗi.

Không cài toàn bộ `requirements-core.txt` lên Python 3.13: nó ghim NumPy
1.26.4, không có wheel tương ứng và buộc Colab build NumPy từ source. Giữ
Torch CUDA do runtime cung cấp, ghi phiên bản thư viện thực tế trong receipt,
và chỉ cài package còn thiếu. Model Stage 2 không unpickle estimator scikit-learn;
Stage 1 receipt lịch sử vẫn giữ fingerprint và source snapshot riêng.

## Tái lập

Tạo session có tên rõ ràng, kiểm tra phần cứng rồi gửi source và Core bundles
đã xác minh. Archive dữ liệu chỉ chứa prepared splits và Core artifacts;
không gửi file raw dưới `.local/data/`.

```sh
colab new -s xaiids-e6 --gpu T4
colab status -s xaiids-e6
colab usage
colab upload -s xaiids-e6 .local/runs/colab-xaiids-e6/source.tar.gz /content/source.tar.gz
colab upload -s xaiids-e6 .local/runs/colab-xaiids-e6/inputs.tar.gz /content/inputs.tar.gz
colab ssh -s xaiids-e6 -- 'mkdir -p /content/xaiids && tar -xzf /content/source.tar.gz -C /content/xaiids && tar -xzf /content/inputs.tar.gz -C /content/xaiids'
colab install -s xaiids-e6 lime==0.2.0.1 pytorch-tabnet==4.1.0 jedi
colab ssh -s xaiids-e6 -- 'python -m pip check'
```

Chạy mỗi dataset một lần bằng wrapper đã khóa protocol. `colab exec` thực thi
trong kernel persistent của Colab; `--timeout 0` bỏ giới hạn im lặng mặc định
30 giây.

```sh
colab exec -s xaiids-e6 --timeout 0 --env XAI_E6_DATASET=nsl-kdd -f scripts/colab_e6_run.py
colab download -s xaiids-e6 /content/xaiids/e6-nsl-full-colab.json .local/runs/e6-nsl-full-colab.json

colab exec -s xaiids-e6 --timeout 0 --env XAI_E6_DATASET=cicids-2017 -f scripts/colab_e6_run.py
colab download -s xaiids-e6 /content/xaiids/e6-cic-full-colab.json .local/runs/e6-cic-full-colab.json
```

Chỉ nhận JSON sau khi đủ cả 5 model seed và thấy dòng `E6 complete`; report
verifier kiểm tiếp source fingerprints, model seed và support.

## KernelSHAP TabNet tầng 2

Runner hỗ trợ NSL-KDD và CICIDS-2017; dùng
[`package_colab_kernelshap.py`](../scripts/package_colab_kernelshap.py) để đóng
gói source cùng năm Core bundles rồi chạy trên T4. Runner dùng chung test rows
được cả năm gate định tuyến, kiểm manifest từng bundle và ghi report riêng
từng seed. Quy trình CICIDS đã chạy xong, có
[protocol, kết quả, hash và lệnh tái lập](cicids-stage2-kernelshap.md); NSL có
[kết quả 5 seed](nsl-stage2-kernelshap.md). Tải đủ artifact trước khi dừng
session.

### KernelSHAP full census

Full census bổ sung chạy riêng một KernelSHAP ranking trên mọi hàng test mà
từng frozen Stage 1 gate định tuyến, cho từng seed 42–46. Nó nạp lại các
bundle Core đã có; không train model và không chạy LIME/masks trên từng alert.
Mỗi alert dùng 256 masks, KernelSHAP seed 42, background 12 hàng train và
đầu ra là xác suất TabNet cho lớp attack mà model dự đoán. So sánh độ ổn định
vẫn dựa trên mẫu phân tầng KernelSHAP đã báo cáo trước đó.

Đóng gói một dataset và tải lên runtime:

```sh
python scripts/package_colab_kernelshap.py --dataset cicids-2017 --out .local/runs/colab-kshap-cicids-census-input.tar.gz
colab upload -s xaiids-kshap-census .local/runs/colab-kshap-cicids-census-input.tar.gz /content/xaiids-cicids-census-input.tar.gz
colab ssh -s xaiids-kshap-census -- 'mkdir -p /content/xaiids-kernelshap && tar -xzf /content/xaiids-cicids-census-input.tar.gz -C /content/xaiids-kernelshap'
colab exec -s xaiids-kshap-census --timeout 0 --env XAI_KERNELSHAP_CENSUS=1 --env XAI_KERNELSHAP_DATASET=cicids-2017 -f scripts/colab_kernelshap_run.py
```

Với archive lớn, `colab upload` có thể timeout. Có thể chia file thành các
phần 8 MB rồi upload tuần tự:

```sh
mkdir -p .local/runs/cicids-upload-parts
split -b 8m -d -a 3 .local/runs/colab-kshap-cicids-census-input.tar.gz .local/runs/cicids-upload-parts/part-
for f in .local/runs/cicids-upload-parts/part-*; do colab upload -s xaiids-kshap-census "$f" "/content/$(basename "$f")" || exit; done
colab ssh -s xaiids-kshap-census -- 'cat /content/part-* > /content/xaiids-cicids-census-input.tar.gz && tar -tzf /content/xaiids-cicids-census-input.tar.gz >/dev/null && tar -xzf /content/xaiids-cicids-census-input.tar.gz -C /content/xaiids-kernelshap && rm /content/part-* /content/xaiids-cicids-census-input.tar.gz'
```

Runner ghi receipt riêng sau mỗi model seed và resume
chỉ khi route-row hash, bundle và fingerprint code còn khớp. Tải từng receipt
ngay khi seed hoàn tất; chỉ dừng runtime sau khi đủ 5 receipt cùng aggregate.
Với phiên census, lệnh dừng là `colab stop -s xaiids-kshap-census`.

Các receipt cuối chỉ gồm số liệu aggregate, hash, support và runtime; không
đưa vector attribution theo từng hàng vào repo. Kết quả là ranking mô tả trên
test split đã sử dụng, không phải holdout độc lập hay bằng chứng faithfulness,
nhân quả hoặc giá trị vận hành SOC.

Khi client timeout hoặc mất kết nối, không chạy lại job ngay. Kiểm tra
`colab status`, `colab log` và file remote qua `colab ls`; một tiến trình đã
khởi chạy có thể vẫn tiếp tục. Dừng runtime bằng `colab stop -s xaiids-e6`
sau khi tải artifacts và log.
