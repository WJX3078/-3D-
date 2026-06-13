import torch
from pathlib import Path

checkpoint_path = Path("./checkpoints/checkpoint_400.pt")

print(f"检查权重文件: {checkpoint_path}")
print(f"文件存在: {checkpoint_path.exists()}")

if checkpoint_path.exists():
    try:
        sd = torch.load(checkpoint_path, map_location="cpu")
        print(f"\n权重文件类型: {type(sd)}")
        
        if isinstance(sd, dict):
            print(f"\n权重文件包含的键: {list(sd.keys())}")
            
            # 检查是否有常见的键
            for key in ['model', 'state_dict', 'optimizer', 'epoch']:
                if key in sd:
                    print(f"  - 找到键: {key}")
                    if key in ['model', 'state_dict']:
                        model_sd = sd[key]
                        print(f"    模型权重键数量: {len(model_sd)}")
                        print(f"    前5个键: {list(model_sd.keys())[:5]}")
        else:
            print(f"权重文件不是字典，直接是 state_dict")
            print(f"键数量: {len(sd)}")
            print(f"前5个键: {list(sd.keys())[:5]}")
            
    except Exception as e:
        print(f"\n加载权重时出错: {e}")
        import traceback
        traceback.print_exc()
