import os
from os import makedirs
from shutil import move
from pathlib import Path
motionless_file_type=[
    "py","cpp","c","css","html","js","json","pyc","xml","iml",
    "yml","yaml","gitignore","ipynb","java","ts","bat","cts","cjs",
    "cmd","ps1"
]
def get_unique_filename(foldname,filename):
    """
    Returns a unique filename by appending a number to the end of the filename if it already exists.
    """
    filename = Path(filename.split('/')[-1])
    dest_path = Path(foldname)
    if not (dest_path / filename).exists():
        return filename
    stem=filename.stem
    suffix=filename.suffix
    i = 1
    new_filename = f"{stem}({i}){suffix}"
    while (dest_path / new_filename).exists():
        new_filename = f"{stem}({i}){suffix}"
        if not (dest_path / filename).exists():
            break
        i += 1
    return new_filename
def create_new_folder(base_path,folder_name):
    if not Path(base_path).exists():
        print(f"文件夹{base_path}不存在，正在创建...")
        return None
    new_folder=Path(base_path+'/'+folder_name)
    makedirs(new_folder,exist_ok=True)
    return base_path+"/"+folder_name
def get_all_files_recursive(folder_path):
    """
    递归获取文件夹及其所有子文件夹中的文件

    Args:
        folder_path: 文件夹路径

    Returns:
        list: 包含所有文件完整路径的列表
    """
    all_files = []
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            file_path = os.path.join(root, file)
            all_files.append(file_path)

    return all_files
def files_move(folder_path):
    all_files = get_all_files_recursive(folder_path)
    files_list = []
    files_types = []
    new_files_path = []
    print(f"找到 {len(all_files)} 个文件（包含子文件夹）：")
    for file in all_files:
        file_name = file.replace("\\", "/")
        suffix_name = file_name.split('.')[-1]
        files_list.append(file_name)
        if suffix_name not in files_types:
            files_types.append(suffix_name)
    tidyup = create_new_folder(folder_path, "tidy_up")
    for i in files_types:
        if i in motionless_file_type:
            continue
        j = create_new_folder(tidyup, i)
        new_files_path.append(j)
    for i in files_list:
        suffix=i.split(".")
        for j in new_files_path:
            if suffix[-1] not in motionless_file_type and suffix[-1] == j.split("/")[-1] and len(suffix)>1:
                move(i, j + "/" + str(get_unique_filename(j, i)))
    print("文件整理完成")
# 使用示例
if __name__ == '__main__':
    path = "D:/Desktop/test/pytorch"
    files_move(path)