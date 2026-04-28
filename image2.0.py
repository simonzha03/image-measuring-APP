#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图片测距软件 - Image Distance Measurement Tool
功能：导入图片、图片列表、手动测距、保存测距信息
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageGrab
import json
import os
from datetime import datetime
import math
import io
import shutil


class MeasurementPoint:
    """测量点类"""
    def __init__(self, x, y, image_x, image_y):
        self.x = x  # Canvas上的坐标
        self.y = y
        self.image_x = image_x  # 图片上的实际坐标
        self.image_y = image_y


class Measurement:
    """测量记录类"""
    def __init__(self, point1, point2, distance_pixels, distance_real=None, unit="px"):
        self.point1 = point1
        self.point2 = point2
        self.distance_pixels = distance_pixels  # 像素距离
        self.distance_real = distance_real  # 实际距离
        self.unit = unit  # 单位
        self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ImageMeasurementApp:
    """图片测距主应用类"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("图片测距软件 v1.0")
        self.root.geometry("1200x800")
        
        # 数据存储
        self.project_name = "新项目"  # 项目名称
        self.images = []  # 图片路径列表
        self.image_names = []  # 图片自定义名称列表
        self.current_image_index = -1
        self.current_image = None
        self.current_photo = None
        self.all_measurements = {}  # 所有图片的测量记录 {image_index: [measurements]}
        self.measurements = []  # 当前图片的测量记录列表
        self.canvas_points = []  # 当前正在测量的点
        self.scale_pixels_per_unit = 1.0  # 每单位长度的像素数（用于转换实际距离）
        self.scale_set = False
        self.unit = "px"  # 默认单位
        
        # 新比例尺逻辑相关
        self.global_real_value = None  # 全局实际长度数值（用户设置）
        self.global_unit = "px"  # 全局单位
        self.first_measurement_on_image = True  # 是否为新图片上的首次测量
        self.image_measurements_count = 0  # 当前图片上的测量次数
        
        # Canvas相关
        self.canvas = None
        self.image_on_canvas = None
        self.canvas_width = 0
        self.canvas_height = 0
        self.image_display_width = 0
        self.image_display_height = 0
        self.image_offset_x = 0
        self.image_offset_y = 0
        self.zoom_level = 1.0
        self.measurement_lines = []  # 已绘制的测量线
        self.measurement_texts = []  # 已绘制的测量文字
        self.temp_line = None  # 临时测量线
        self.point_markers = []  # 点标记
        
        # 拖拽相关
        self.dragging = False
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.canvas_scroll_x = 0
        self.canvas_scroll_y = 0
        
        # 测量模式
        self.measuring = False
        
        self.setup_ui()
        self.setup_bindings()
        
        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def setup_ui(self):
        """设置UI界面"""
        # 主布局
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # ===== 顶部工具栏 =====
        toolbar = ttk.Frame(main_frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(toolbar, text="📁 导入图片", command=self.import_images).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📏 开始测量", command=self.toggle_measurement_mode).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="⚙ 设置比例尺", command=self.set_scale).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📤 导出测量数据", command=self.export_measurements).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="📤 导出图片列表", command=self.export_image_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="🗑 清除测量", command=self.clear_measurements).pack(side=tk.LEFT, padx=2)
        
        # 状态栏
        self.status_var = tk.StringVar(value="就绪 - 请导入图片开始")
        status_bar = ttk.Label(toolbar, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.RIGHT, padx=5, fill=tk.X, expand=True)
                              
        # ===== 主内容区 =====
        content_frame = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # 左侧 - 图片列表面板
        self.left_panel = ttk.Frame(content_frame, width=250)
        content_frame.add(self.left_panel, weight=0)
        
        # 项目名称区域
        project_frame = ttk.Frame(self.left_panel)
        project_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(project_frame, text="项目名称:", font=("Microsoft YaHei", 9)).pack(side=tk.LEFT)
        self.project_name_label = ttk.Label(project_frame, text="新项目", font=("Microsoft YaHei", 9, "bold"), foreground="blue")
        self.project_name_label.pack(side=tk.LEFT, padx=5)
        self.project_name_label.bind("<Double-1>", self.on_project_name_double_click)
        
        ttk.Label(self.left_panel, text="图片列表", font=("Microsoft YaHei", 10, "bold")).pack(pady=5)
        
        # 图片列表表格（带序号）
        list_frame = ttk.Frame(self.left_panel)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 使用Treeview显示图片列表（带序号和名称）
        columns = ("序号", "名称")
        self.image_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=20)
        self.image_tree.heading("序号", text="序号")
        self.image_tree.heading("名称", text="名称")
        self.image_tree.column("序号", width=50, anchor=tk.CENTER)
        self.image_tree.column("名称", width=150)
        self.image_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 绑定双击事件用于编辑名称
        self.image_tree.bind("<Double-1>", self.on_image_name_double_click)
        
        list_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.image_tree.yview)
        self.image_tree.configure(yscrollcommand=list_scrollbar.set)
        list_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.image_tree.bind("<<TreeviewSelect>>", self.on_image_select)
        
        # 图片列表操作按钮
        ttk.Button(self.left_panel, text="移除选中", command=self.remove_selected_image).pack(pady=2)
        ttk.Button(self.left_panel, text="全部移除", command=self.clear_all_images).pack(pady=2)
        
        # 中间 - 图片显示区域
        center_frame = ttk.Frame(content_frame)
        content_frame.add(center_frame, weight=1)
        
        # Canvas容器（用于缩放和拖拽）
        canvas_container = ttk.Frame(center_frame)
        canvas_container.pack(fill=tk.BOTH, expand=True)
        
        # Canvas
        self.canvas = tk.Canvas(canvas_container, bg="gray90", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # 测量模式指示器
        self.mode_label = ttk.Label(center_frame, text="", foreground="red", font=("Microsoft YaHei", 9, "bold"))
        self.mode_label.pack(pady=2)
        
        # 右侧 - 测量信息面板
        self.right_panel = ttk.Frame(content_frame, width=220)
        content_frame.add(self.right_panel, weight=0)
        
        # --- 测量信息（缩小版）---
        ttk.Label(self.right_panel, text="测量信息", font=("Microsoft YaHei", 9, "bold")).pack(pady=(5,2))
        
        table_frame = ttk.Frame(self.right_panel)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=2)
        
        columns = ("序号", "实际距离")
        self.measurement_tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
        self.measurement_tree.heading("序号", text="序号")
        self.measurement_tree.heading("实际距离", text="实际距离")
        self.measurement_tree.column("序号", width=50, anchor=tk.CENTER)
        self.measurement_tree.column("实际距离", width=100)
        
        tree_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.measurement_tree.yview)
        self.measurement_tree.configure(yscrollcommand=tree_scrollbar.set)
        self.measurement_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 测量操作按钮
        btn_frame = ttk.Frame(self.right_panel)
        btn_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(btn_frame, text="删除选中", command=self.delete_selected_measurement).pack(side=tk.LEFT, padx=1)
        ttk.Button(btn_frame, text="全部删除", command=self.clear_all_measurements).pack(side=tk.LEFT, padx=1)
        
        # --- 测量汇总（新增）---
        ttk.Label(self.right_panel, text="测量汇总", font=("Microsoft YaHei", 9, "bold")).pack(pady=(8,2))
        
        summary_frame = ttk.Frame(self.right_panel)
        summary_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=2)
        
        summary_columns = ("序号", "实际距离")
        self.summary_tree = ttk.Treeview(summary_frame, columns=summary_columns, show="headings", height=6)
        self.summary_tree.heading("序号", text="序号")
        self.summary_tree.heading("实际距离", text="实际距离")
        self.summary_tree.column("序号", width=50, anchor=tk.CENTER)
        self.summary_tree.column("实际距离", width=100)
        
        summary_scrollbar = ttk.Scrollbar(summary_frame, orient=tk.VERTICAL, command=self.summary_tree.yview)
        self.summary_tree.configure(yscrollcommand=summary_scrollbar.set)
        self.summary_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        summary_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 测量汇总操作按钮
        summary_btn_frame = ttk.Frame(self.right_panel)
        summary_btn_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(summary_btn_frame, text="删除选中", command=self.delete_selected_summary).pack(side=tk.LEFT, padx=1)
        ttk.Button(summary_btn_frame, text="全部删除", command=self.clear_all_summary).pack(side=tk.LEFT, padx=1)
        
        # 比例尺信息
        scale_frame = ttk.LabelFrame(self.right_panel, text="比例尺信息", padding=5)
        scale_frame.pack(fill=tk.X, padx=5, pady=2)
        self.scale_info_var = tk.StringVar(value="未设置比例尺")
        ttk.Label(scale_frame, textvariable=self.scale_info_var, font=("Microsoft YaHei", 8)).pack()
        
        # 当前距离显示
        dist_frame = ttk.LabelFrame(self.right_panel, text="当前测量", padding=5)
        dist_frame.pack(fill=tk.X, padx=5, pady=2)
        self.current_dist_var = tk.StringVar(value="-")
        ttk.Label(dist_frame, textvariable=self.current_dist_var, font=("Microsoft YaHei", 10, "bold")).pack()
        
    def setup_bindings(self):
        """设置事件绑定"""
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Configure>", self.on_canvas_resize)
        
        # 绑定Ctrl+V粘贴快捷键
        self.root.bind("<Control-v>", self.on_paste)
        self.root.bind("<Control-V>", self.on_paste)
        
    def on_paste(self, event=None):
        """处理Ctrl+V粘贴图片 - 使用Pillow ImageGrab"""
        try:
            img = ImageGrab.grabclipboard()

            if img is None or img.size[0] == 0 or img.size[1] == 0:
                messagebox.showwarning("提示", "剪贴板中没有图片")
                return

            # 创建temp文件夹
            temp_dir = os.path.join(os.path.dirname(__file__), "temp")
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)

            timestamp = int(datetime.now().timestamp() * 1000)
            temp_path = os.path.join(temp_dir, f"temp_paste_{timestamp}.png")
            img.save(temp_path)

            if temp_path not in self.images:
                self.images.append(temp_path)
                self.image_names.append(f"粘贴的图片{len(self.images)}")
                index = len(self.images)
                self.image_tree.insert("", tk.END, iid=str(index), values=(index, self.image_names[-1]))
                self.all_measurements[index - 1] = []
                self.status_var.set("已从剪贴板导入图片")

                if self.current_image_index == -1:
                    self.image_tree.selection_set(str(index))
        except Exception as e:
            messagebox.showwarning("提示", "错误")
    
    def import_images(self):
        """导入图片"""
        filetypes = [
            ("图片文件", "*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp"),
            ("所有文件", "*.*")
        ]
        files = filedialog.askopenfilenames(
            title="选择图片文件",
            filetypes=filetypes
        )
        
        if files:
            for file_path in files:
                if file_path not in self.images:
                    self.images.append(file_path)
                    filename = os.path.basename(file_path)
                    self.image_names.append(filename)  # 使用文件名作为默认名称
                    index = len(self.images)
                    self.image_tree.insert("", tk.END, iid=str(index), values=(index, filename))
                    # 初始化该图片的测量记录
                    self.all_measurements[index - 1] = []
            
            self.status_var.set(f"已导入 {len(files)} 张图片")
            
            # 自动选中第一张图片
            if self.current_image_index == -1 and self.images:
                self.image_tree.selection_set(str(1))
    
    def on_project_name_double_click(self, event):
        """双击编辑项目名称"""
        # 获取标签的位置
        x = self.project_name_label.winfo_x()
        y = self.project_name_label.winfo_y()
        width = self.project_name_label.winfo_width()
        height = self.project_name_label.winfo_height()
        
        # 创建编辑框
        entry = ttk.Entry(self.left_panel, width=15, font=("Microsoft YaHei", 9, "bold"))
        entry.place(x=x, y=y, width=width + 50, height=height)
        entry.insert(0, self.project_name)
        entry.focus_set()
        entry.select_range(0, tk.END)
        
        def save_name(event=None):
            new_name = entry.get().strip()
            if new_name:
                # 验证名称（类似Windows文件名规则）
                invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
                if any(c in new_name for c in invalid_chars):
                    messagebox.showwarning("警告", "名称不能包含以下字符: < > : \" / \\ | ? *")
                    return
                self.project_name = new_name
                self.project_name_label.config(text=new_name)
            entry.destroy()
        
        entry.bind("<Return>", save_name)
        entry.bind("<Escape>", lambda e: entry.destroy())
        entry.bind("<FocusOut>", save_name)
    
    def on_image_name_double_click(self, event):
        """双击编辑图片名称"""
        selection = self.image_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        index = int(item) - 1
        if index < 0 or index >= len(self.image_names):
            return
        
        # 创建编辑框
        x, y, width, height = self.image_tree.bbox(item, column="名称")
        if x is None:
            return
        
        entry = ttk.Entry(self.image_tree, width=15)
        entry.place(x=x, y=y, width=width, height=height)
        entry.insert(0, self.image_names[index])
        entry.focus_set()
        entry.select_range(0, tk.END)
        
        def save_name(event=None):
            new_name = entry.get().strip()
            if new_name:
                # 验证名称（类似Windows文件名规则）
                invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
                if any(c in new_name for c in invalid_chars):
                    messagebox.showwarning("警告", "名称不能包含以下字符: < > : \" / \\ | ? *")
                    return
                self.image_names[index] = new_name
                self.image_tree.set(item, column="名称", value=new_name)
            entry.destroy()
        
        entry.bind("<Return>", save_name)
        entry.bind("<Escape>", lambda e: entry.destroy())
        entry.bind("<FocusOut>", save_name)
    
    def toggle_measurement_mode(self):
        """切换测量模式"""
        if not self.images or self.current_image_index == -1:
            messagebox.showwarning("警告", "请先导入并选择一张图片！")
            return
        
        self.measuring = not self.measuring
        
        if self.measuring:
            self.mode_label.config(text="📏 测量模式 - 点击图片选择两个点")
            self.canvas.config(cursor="cross")
            self.status_var.set("测量模式：在图片上点击选择两个点")
        else:
            self.mode_label.config(text="")
            self.canvas.config(cursor="arrow")
            self.status_var.set("就绪")
            self.canvas_points = []
            if self.temp_line:
                self.canvas.delete(self.temp_line)
                self.temp_line = None
    
    def set_scale(self):
        """设置比例尺 - 用户设置全局实际长度数值"""
        dialog = ScaleDialog(self.root)
        if dialog.result:
            self.global_real_value = dialog.value
            self.global_unit = dialog.unit
            self.scale_set = True
            
            # 如果是新图片，首次测量时会设置比例尺
            if self.first_measurement_on_image:
                self.scale_info_var.set(f"已设置参考长度: {dialog.value} {dialog.unit}\n将在首次测量后自动计算比例尺")
            else:
                # 已有测量，使用当前比例尺
                self.scale_info_var.set(f"参考长度: {dialog.value} {dialog.unit}\n当前比例: 1 {dialog.unit} = {self.scale_pixels_per_unit:.2f} 像素")
            
            self.status_var.set(f"已设置参考长度: {dialog.value} {dialog.unit}")
    
    def on_canvas_click(self, event):
        """Canvas点击事件"""
        if not self.measuring:
            # 开始拖拽
            self.dragging = True
            self.drag_start_x = event.x
            self.drag_start_y = event.y
            return
        
        if not self.images or self.current_image_index == -1:
            return
        
        # 检查点击是否在图片范围内
        img_x, img_y = self.canvas_to_image_coords(event.x, event.y)
        if img_x < 0 or img_y < 0 or img_x > self.current_image.width or img_y > self.current_image.height:
            return
        
        # 添加测量点
        if len(self.canvas_points) < 2:
            point = MeasurementPoint(event.x, event.y, img_x, img_y)
            self.canvas_points.append(point)
            
            # 绘制点标记
            r = 4
            marker = self.canvas.create_oval(
                event.x - r, event.y - r, event.x + r, event.y + r,
                fill="red", outline="white", width=2, tags="point_marker"
            )
            self.point_markers.append(marker)
            
            # 绘制临时线
            if len(self.canvas_points) == 1:
                if self.temp_line:
                    self.canvas.delete(self.temp_line)
                self.temp_line = self.canvas.create_line(
                    event.x, event.y, event.x, event.y,
                    fill="red", width=2, dash=(4, 4), tags="temp_line"
                )
            elif len(self.canvas_points) == 2:
                # 完成测量
                self.complete_measurement()
    
    def on_canvas_drag(self, event):
        """Canvas拖拽事件"""
        if self.dragging and not self.measuring:
            # 拖拽移动图片
            dx = event.x - self.drag_start_x
            dy = event.y - self.drag_start_y
            self.canvas.scroll(dx, dy)
            self.drag_start_x = event.x
            self.drag_start_y = event.y
            return
        
        if self.measuring and len(self.canvas_points) == 1 and self.temp_line:
            # 更新临时线
            p1 = self.canvas_points[0]
            self.canvas.coords(self.temp_line, p1.x, p1.y, event.x, event.y)
    
    def on_canvas_release(self, event):
        """Canvas释放事件"""
        self.dragging = False
    
    def on_mouse_wheel(self, event):
        """鼠标滚轮事件 - 缩放"""
        if not self.images or self.current_image_index == -1:
            return
        
        # 获取当前缩放级别
        factor = 1.1 if event.delta > 0 else 0.9
        new_zoom = self.zoom_level * factor
        
        # 限制缩放范围
        if new_zoom < 0.1 or new_zoom > 10:
            return
        
        self.zoom_level = new_zoom
        self.display_current_image()
    
    def on_canvas_resize(self, event):
        """Canvas大小变化"""
        if self.current_image:
            self.display_current_image()
    
    def on_image_select(self, event):
        """图片选择事件"""
        selection = self.image_tree.selection()
        if not selection:
            return
        
        index_str = selection[0]
        index = int(index_str) - 1
        if index == self.current_image_index:
            return
        
        self.current_image_index = index
        self.load_image(self.images[index])
    
    def load_image(self, image_path):
        """加载图片 - 更换图片后清空Canvas上的标记，但不清空测量信息存储"""
        try:
            # 清空Canvas上的标记（不清空测量记录存储）
            self.canvas.delete("all")
            self.measurement_lines = []
            self.measurement_texts = []
            self.point_markers = []
            self.canvas_points = []
            self.current_dist_var.set("-")
            
            # 重置首次测量标志
            self.first_measurement_on_image = True
            self.image_measurements_count = 0
            
            # 加载该图片之前保存的测量记录（但不显示在Canvas上）
            if self.current_image_index in self.all_measurements:
                self.measurements = self.all_measurements[self.current_image_index]
            else:
                self.measurements = []
            
            # 更新测量列表显示
            self.update_measurement_list()
            
            # 如果有全局参考长度，更新比例尺信息显示
            if self.global_real_value is not None:
                self.scale_info_var.set(f"参考长度: {self.global_real_value} {self.global_unit}\n将在首次测量后自动计算比例尺")
            
            # 加载新图片
            self.current_image = Image.open(image_path)
            self.zoom_level = 1.0
            self.display_current_image()
            self.status_var.set(f"已加载: {os.path.basename(image_path)}")
        except Exception as e:
            messagebox.showerror("错误", f"无法加载图片: {e}")
    
    def display_current_image(self):
        """显示当前图片"""
        if not self.current_image:
            return
        
        # 计算缩放后的尺寸
        img_w, img_h = self.current_image.size
        canvas_w = self.canvas.winfo_width()
        canvas_h = self.canvas.winfo_height()
        
        if canvas_w <= 1 or canvas_h <= 1:
            return
        
        # 应用缩放
        new_w = int(img_w * self.zoom_level)
        new_h = int(img_h * self.zoom_level)
        
        # 如果图片比Canvas大，调整显示
        self.image_display_width = new_w
        self.image_display_height = new_h
        
        # 调整Canvas大小以适应图片
        self.canvas.config(scrollregion=(0, 0, new_w, new_h))
        
        # 缩放图片
        resized = self.current_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
        self.current_photo = ImageTk.PhotoImage(resized)
        
        # 清除Canvas并重绘
        self.canvas.delete("all")
        self.measurement_lines = []
        self.measurement_texts = []
        self.point_markers = []
        
        # 绘制图片
        self.image_on_canvas = self.canvas.create_image(0, 0, anchor=tk.NW, image=self.current_photo)
        
        # 重新绘制所有测量线
        for measurement in self.measurements:
            self.redraw_measurement(measurement)
    
    def canvas_to_image_coords(self, canvas_x, canvas_y):
        """将Canvas坐标转换为图片坐标"""
        # 考虑缩放
        img_x = canvas_x / self.zoom_level
        img_y = canvas_y / self.zoom_level
        return img_x, img_y
    
    def complete_measurement(self):
        """完成一次测量 - 新比例尺逻辑：首次测量使用像素值作为比例尺"""
        if len(self.canvas_points) != 2:
            return
        
        p1, p2 = self.canvas_points
        
        # 计算像素距离
        dx = p2.image_x - p1.image_x
        dy = p2.image_y - p1.image_y
        distance_pixels = math.sqrt(dx * dx + dy * dy)
        
        # 新比例尺逻辑处理
        distance_real = None
        display_unit = "px"
        
        if self.scale_set and self.global_real_value is not None:
            if self.first_measurement_on_image:
                # 首次测量：使用当前像素值作为参考长度的像素数
                self.scale_pixels_per_unit = distance_pixels / self.global_real_value
                self.unit = self.global_unit
                self.first_measurement_on_image = False
                self.scale_info_var.set(f"比例尺已确定: 1 {self.global_unit} = {self.scale_pixels_per_unit:.2f} 像素\n参考长度: {self.global_real_value} {self.global_unit}")
                self.status_var.set(f"首次测量完成，比例尺已自动设置: 1 {self.global_unit} = {self.scale_pixels_per_unit:.2f} 像素")
            
            # 计算实际距离
            distance_real = distance_pixels / self.scale_pixels_per_unit
            display_unit = self.unit
        elif self.scale_set:
            # 没有设置全局参考值，使用默认比例尺
            distance_real = distance_pixels / self.scale_pixels_per_unit
            display_unit = self.unit
        
        # 创建测量记录
        measurement = Measurement(
            p1, p2, 
            distance_pixels, 
            distance_real,
            display_unit if distance_real is not None else "px"
        )
        self.measurements.append(measurement)
        # 保存到全局存储
        self.all_measurements[self.current_image_index] = self.measurements
        self.image_measurements_count += 1
        
        # 绘制测量线
        self.draw_measurement_line(measurement)
        
        # 更新测量列表
        self.update_measurement_list()
        
        # 更新当前距离显示
        if distance_real is not None:
            self.current_dist_var.set(f"{distance_real:.2f} {display_unit}")
        else:
            self.current_dist_var.set(f"{distance_pixels:.2f} px")
        
        # 重置测量点
        self.canvas_points = []
        if self.temp_line:
            self.canvas.delete(self.temp_line)
            self.temp_line = None
        
        self.status_var.set(f"测量完成: {distance_pixels:.2f} 像素" + 
                          (f" ({distance_real:.2f} {display_unit})" if distance_real else ""))
    
    def draw_measurement_line(self, measurement):
        """绘制测量线"""
        p1, p2 = measurement.point1, measurement.point2
        
        # 计算缩放后的坐标
        scaled_p1_x = p1.image_x * self.zoom_level
        scaled_p1_y = p1.image_y * self.zoom_level
        scaled_p2_x = p2.image_x * self.zoom_level
        scaled_p2_y = p2.image_y * self.zoom_level
        
        # 绘制线
        line = self.canvas.create_line(
            scaled_p1_x, scaled_p1_y, scaled_p2_x, scaled_p2_y,
            fill="blue", width=2, tags="measurement"
        )
        self.measurement_lines.append(line)
        
        # 计算中点
        mid_x = (scaled_p1_x + scaled_p2_x) / 2
        mid_y = (scaled_p1_y + scaled_p2_y) / 2
        
        # 显示距离
        if measurement.distance_real is not None:
            dist_text = f"{measurement.distance_real:.2f} {measurement.unit}"
        else:
            dist_text = f"{measurement.distance_pixels:.2f} px"
        
        text = self.canvas.create_text(
            mid_x, mid_y - 10,
            text=dist_text,
            fill="blue", font=("Arial", 10, "bold"),
            tags="measurement_text"
        )
        self.measurement_texts.append(text)
    
    def redraw_measurement(self, measurement):
        """重新绘制测量（缩放后）"""
        p1, p2 = measurement.point1, measurement.point2
        
        # 缩放坐标
        new_p1_x = p1.image_x * self.zoom_level
        new_p1_y = p1.image_y * self.zoom_level
        new_p2_x = p2.image_x * self.zoom_level
        new_p2_y = p2.image_y * self.zoom_level
        
        # 绘制线
        line = self.canvas.create_line(
            new_p1_x, new_p1_y, new_p2_x, new_p2_y,
            fill="blue", width=2, tags="measurement"
        )
        self.measurement_lines.append(line)
        
        # 计算中点
        mid_x = (new_p1_x + new_p2_x) / 2
        mid_y = (new_p1_y + new_p2_y) / 2
        
        # 显示距离
        if measurement.distance_real is not None:
            dist_text = f"{measurement.distance_real:.2f} {measurement.unit}"
        else:
            dist_text = f"{measurement.distance_pixels:.2f} px"
        
        text = self.canvas.create_text(
            mid_x, mid_y - 10,
            text=dist_text,
            fill="blue", font=("Arial", 10, "bold"),
            tags="measurement_text"
        )
        self.measurement_texts.append(text)
    
    def update_measurement_list(self):
        """更新测量列表 - 只保留序号和实际距离"""
        # 清除现有项
        for item in self.measurement_tree.get_children():
            self.measurement_tree.delete(item)
        
        # 添加新项 - 只保留序号和实际距离
        for i, m in enumerate(self.measurements, 1):
            real_dist = f"{m.distance_real:.2f} {m.unit}" if m.distance_real is not None else "-"
            self.measurement_tree.insert("", tk.END, values=(i, real_dist))
        
        # 更新测量汇总
        self.update_summary()
    
    def update_summary(self):
        """更新测量汇总 - 汇总每张图片第二次测量的实际距离"""
        # 清除现有项
        for item in self.summary_tree.get_children():
            self.summary_tree.delete(item)
        
        # 遍历所有图片的测量记录，获取第二次测量的实际距离
        summary_index = 0
        for img_idx in sorted(self.all_measurements.keys()):
            measurements = self.all_measurements[img_idx]
            # 获取第二次测量（索引为1）
            if len(measurements) >= 2:
                m = measurements[1]  # 第二次测量
                summary_index += 1
                if m.distance_real is not None:
                    real_dist = f"{m.distance_real:.2f} {m.unit}"
                else:
                    real_dist = "-"
                self.summary_tree.insert("", tk.END, values=(summary_index, real_dist))
    

    
    def export_measurements(self):
        """导出测量汇总数据到剪贴板"""
        # 检查是否有汇总数据（每张图片的第二次测量）
        has_summary = False
        for measurements in self.all_measurements.values():
            if len(measurements) >= 2:
                has_summary = True
                break
        
        if not has_summary:
            messagebox.showwarning("警告", "没有测量汇总数据可导出！需要至少一张图片有第二次测量记录。")
            return
        
        try:
            # 生成CSV格式文本
            csv_text = "序号,图片名称,第二次测量实际距离,单位\n"
            summary_idx = 0
            for img_idx in sorted(self.all_measurements.keys()):
                measurements = self.all_measurements[img_idx]
                if len(measurements) >= 2:
                    summary_idx += 1
                    m = measurements[1]  # 第二次测量
                    # 获取图片名称（使用自定义名称或默认名称）
                    img_name = self.image_names[img_idx] if img_idx < len(self.image_names) else f"图片{img_idx+1}"
                    real_dist = f"{m.distance_real:.2f}" if m.distance_real is not None else ""
                    unit = m.unit if m.unit else "px"
                    csv_text += f"{summary_idx},{img_name},{real_dist},{unit}\n"
            
            # 复制到剪贴板
            self.root.clipboard_clear()
            self.root.clipboard_append(csv_text)
            self.status_var.set("测量汇总数据已复制到剪贴板")
            messagebox.showinfo("成功", "测量汇总数据已复制到剪贴板！\n可以直接粘贴到Excel或其他应用中。")
            
        except Exception as e:
            messagebox.showerror("错误", f"复制到剪贴板失败: {e}")
    
    def export_image_list(self):
        """导出图片列表到本地文件夹（包含测量标记）"""
        if not self.images:
            messagebox.showwarning("警告", "没有图片可导出！")
            return
        
        # 让用户选择存储位置
        save_dir = filedialog.askdirectory(
            title="选择保存位置"
        )
        
        if not save_dir:
            return
        
        try:
            # 创建以项目名称命名的文件夹
            project_dir = os.path.join(save_dir, self.project_name)
            if not os.path.exists(project_dir):
                os.makedirs(project_dir)
            
            exported_count = 0
            for i, img_path in enumerate(self.images):
                if os.path.exists(img_path):
                    # 获取图片名称（使用自定义名称或默认文件名）
                    img_name = self.image_names[i] if i < len(self.image_names) else os.path.basename(img_path)
                    # 确保文件名有效
                    invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
                    for char in invalid_chars:
                        img_name = img_name.replace(char, '_')
                    
                    # 获取文件扩展名
                    _, ext = os.path.splitext(img_path)
                    if not ext:
                        ext = '.png'
                    
                    # 目标文件路径
                    dest_path = os.path.join(project_dir, f"{i+1}--{img_name}{ext}")
                    
                    # 如果文件已存在，添加序号
                    if os.path.exists(dest_path):
                        base, extension = os.path.splitext(f"{i+1}--{img_name}{ext}")
                        counter = 1
                        while os.path.exists(dest_path):
                            dest_path = os.path.join(project_dir, f"{base}_{counter}{extension}")
                            counter += 1
                    
                    # 生成带有测量标记的图片
                    self.export_image_with_markers(img_path, i, dest_path)
                    exported_count += 1
            
            # 生成JSON索引文件
            self.generate_json_index(project_dir)
            
            self.status_var.set(f"已导出 {exported_count} 张图片到: {project_dir}")
            messagebox.showinfo("成功", f"已导出 {exported_count} 张图片到:\n{project_dir}\n同时生成了JSON索引文件")
            
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {e}")
    
    def generate_json_index(self, project_dir):
        """生成JSON索引文件"""
        # 解析图片名称并生成索引
        sequence = []
        
        for i, img_path in enumerate(self.images):
            if os.path.exists(img_path):
                # 获取图片名称（使用自定义名称或默认文件名）
                img_name = self.image_names[i] if i < len(self.image_names) else os.path.basename(img_path)
                
                # 获取文件扩展名
                _, ext = os.path.splitext(img_path)
                if not ext:
                    ext = '.png'
                
                # 生成导出文件名（与实际导出的文件名一致）
                filename = f"{i+1}--{img_name}{ext}"
                
                # 解析参数（格式：序号--电压-气压-频率-状态）
                params = self.parse_image_name(filename)
                
                sequence.append({
                    "file": filename,
                    "params": params
                })
        
        # 生成JSON数据
        json_data = {
            "batch_id": "1",  # 可以根据需要修改为动态生成
            "image_count": len(sequence),
            "naming_rule": "序号--电压(kV)-气压(Pa)-频率(Hz)-状态",
            "sequence": sequence
        }
        
        # 保存JSON文件
        json_path = os.path.join(project_dir, "index.json")
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
    
    def parse_image_name(self, filename):
        """解析图片名称，提取参数（格式：序号--电压-气压-频率-状态）"""
        # 默认参数
        params = {
            "v": 0,
            "p": 0,
            "f": 0.0,
            "is_unstable": False,
            "status": "",
            "break_down": False,
            "snap_through": False,
            "instability": False
        }
        
        try:
            # 移除扩展名
            name_without_ext = os.path.splitext(filename)[0]
            
            # 按格式解析：序号--电压-气压-频率-状态
            # 先按 `--` 分割，取第二部分（参数部分）
            parts = name_without_ext.split('--')
            if len(parts) >= 2:
                param_part = parts[1]
                param_items = param_part.split('-')
                
                if len(param_items) >= 1:
                    params["v"] = float(param_items[0]) if param_items[0] else 0
                if len(param_items) >= 2:
                    params["p"] = float(param_items[1]) if param_items[1] else 0
                if len(param_items) >= 3:
                    params["f"] = float(param_items[2]) if param_items[2] else 0.0
                if len(param_items) >= 4:
                    status = param_items[3].upper()
                    params["status"] = status
                    
                    # 解析状态：B: Break Down; S: Snap-through; I: Instability
                    # 组合状态如SB表示Snap-through and Break Down
                    params["break_down"] = "B" in status
                    params["snap_through"] = "S" in status
                    params["instability"] = "I" in status
                    
                    # 有状态标记表示不稳定（标记内容就是具体的不稳定形式），无状态标记表示默认稳定
                    params["is_unstable"] = params["break_down"] or params["snap_through"] or params["instability"]
            
        except Exception as e:
            # 解析失败时使用默认参数
            pass
        
        return params
    
    def export_image_with_markers(self, img_path, img_index, dest_path):
        """导出带有测量标记的图片"""
        try:
            # 加载原始图片
            img = Image.open(img_path).convert('RGB')
            img_width, img_height = img.size
            
            # 获取该图片的测量记录
            measurements = self.all_measurements.get(img_index, [])
            
            if not measurements:
                # 没有测量记录，直接复制原图
                img.save(dest_path, 'PNG')
                return
            
            # 使用PIL绘制测量标记
            from PIL import ImageDraw, ImageFont
            
            draw = ImageDraw.Draw(img)
            
            # 尝试加载字体
            try:
                font = ImageFont.truetype("arial.ttf", max(12, img_width // 50))
            except:
                font = ImageFont.load_default()
            
            for m in measurements:
                p1 = m.point1
                p2 = m.point2
                
                # 绘制端点（红色圆点）
                r = max(3, img_width // 200)
                draw.ellipse([p1.image_x - r, p1.image_y - r, p1.image_x + r, p1.image_y + r], 
                           fill='red', outline='white')
                draw.ellipse([p2.image_x - r, p2.image_y - r, p2.image_x + r, p2.image_y + r], 
                           fill='red', outline='white')
                
                # 绘制测量线（蓝色）
                draw.line([p1.image_x, p1.image_y, p2.image_x, p2.image_y], fill='blue', width=max(2, img_width // 300))
                
                # 计算中点
                mid_x = (p1.image_x + p2.image_x) / 2
                mid_y = (p1.image_y + p2.image_y) / 2
                
                # 显示距离文字
                if m.distance_real is not None:
                    dist_text = f"{m.distance_real:.2f} {m.unit}"
                else:
                    dist_text = f"{m.distance_pixels:.2f} px"
                
                # 绘制文字背景（白色矩形）
                bbox = draw.textbbox((mid_x - 50, mid_y - 20), dist_text, font=font)
                draw.rectangle(bbox, fill='white')
                
                # 绘制文字
                draw.text((mid_x - 50, mid_y - 20), dist_text, fill='blue', font=font)
            
            # 保存图片
            img.save(dest_path, 'PNG')
            
        except Exception as e:
            # 如果生成带标记图片失败，复制原图
            try:
                shutil.copy2(img_path, dest_path)
            except:
                pass
    
    def clear_measurements(self):
        """清除当前图片上的测量"""
        if self.measuring:
            self.measuring = False
            self.mode_label.config(text="")
            self.canvas.config(cursor="arrow")
            self.canvas_points = []
            if self.temp_line:
                self.canvas.delete(self.temp_line)
                self.temp_line = None
        
        # 清除Canvas上的测量标记
        self.canvas.delete("measurement")
        self.canvas.delete("measurement_text")
        self.canvas.delete("point_marker")
        self.measurement_lines = []
        self.measurement_texts = []
        self.point_markers = []
        
        # 清除当前图片的测量记录
        self.measurements = []
        self.all_measurements[self.current_image_index] = []
        self.current_dist_var.set("-")
        self.update_measurement_list()
        self.status_var.set("已清除所有测量")
    
    def clear_all_measurements(self):
        """删除所有测量记录"""
        has_data = any(self.all_measurements.values())
        if not has_data:
            return
        
        if messagebox.askyesno("确认", "确定要删除所有测量记录吗？"):
            self.all_measurements = {}
            self.measurements = []
            self.current_dist_var.set("-")
            self.update_measurement_list()
            self.status_var.set("已删除所有测量记录")
    
    def clear_all_summary(self):
        """删除所有汇总记录（删除所有图片的第二次测量）"""
        has_summary = False
        for measurements in self.all_measurements.values():
            if len(measurements) >= 2:
                has_summary = True
                break
        
        if not has_summary:
            return
        
        if messagebox.askyesno("确认", "确定要删除所有汇总记录吗？"):
            # 遍历所有图片，删除第二次测量
            for img_idx in self.all_measurements:
                measurements = self.all_measurements[img_idx]
                if len(measurements) >= 2:
                    measurements.pop(1)
            
            self.update_measurement_list()
            self.status_var.set("已删除所有汇总记录")
    
    def delete_selected_summary(self):
        """删除选中的汇总记录（删除对应图片的第二次测量）"""
        selection = self.summary_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的汇总记录！")
            return
        
        if messagebox.askyesno("确认", "确定要删除选中的汇总记录吗？这将删除对应图片的第二次测量。"):
            # 获取选中的汇总项索引
            for item in selection:
                summary_idx = self.summary_tree.index(item)
                # 找到对应的图片索引
                count = 0
                for img_idx in sorted(self.all_measurements.keys()):
                    measurements = self.all_measurements[img_idx]
                    if len(measurements) >= 2:
                        if count == summary_idx:
                            # 删除该图片的第二次测量（索引1）
                            if len(measurements) > 1:
                                measurements.pop(1)
                            break
                        count += 1
            
            self.update_measurement_list()
            self.status_var.set("已删除选中的汇总记录")
    
    def delete_selected_measurement(self):
        """删除选中的测量记录"""
        selection = self.measurement_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的测量记录！")
            return
        
        if messagebox.askyesno("确认", "确定要删除选中的测量记录吗？"):
            # 获取所有选中项（倒序删除避免索引问题）
            indices = []
            for item in selection:
                index = self.measurement_tree.index(item)
                indices.append(index)
            
            # 倒序删除
            for index in sorted(indices, reverse=True):
                if 0 <= index < len(self.measurements):
                    self.measurements.pop(index)
            
            # 更新全局存储
            self.all_measurements[self.current_image_index] = self.measurements
            
            # 重绘Canvas
            self.canvas.delete("measurement")
            self.canvas.delete("measurement_text")
            self.canvas.delete("point_marker")
            self.measurement_lines = []
            self.measurement_texts = []
            self.point_markers = []
            
            for m in self.measurements:
                self.redraw_measurement(m)
            
            self.update_measurement_list()
            self.status_var.set("已删除选中的测量记录")
    
    def remove_selected_image(self):
        """移除选中的图片"""
        selection = self.image_tree.selection()
        if not selection:
            return
        
        index_str = selection[0]
        index = int(index_str) - 1
        
        # 删除图片
        self.images.pop(index)
        self.image_tree.delete(index_str)
        
        # 删除该图片的测量记录
        if index in self.all_measurements:
            del self.all_measurements[index]
        
        if self.current_image_index == index:
            self.current_image_index = -1
            self.current_image = None
            self.canvas.delete("all")
            self.measurements = []
            self.update_measurement_list()
        elif self.current_image_index > index:
            self.current_image_index -= 1
        
        # 更新列表序号
        self.refresh_image_list_numbers()
    
    def clear_all_images(self):
        """清除所有图片"""
        if not self.images:
            return
        
        if messagebox.askyesno("确认", "确定要移除所有图片吗？"):
            self.images = []
            for item in self.image_tree.get_children():
                self.image_tree.delete(item)
            self.current_image_index = -1
            self.current_image = None
            self.canvas.delete("all")
            self.measurements = []
            self.all_measurements = {}
            self.update_measurement_list()
            self.status_var.set("已清除所有图片")
    
    def refresh_image_list_numbers(self):
        """刷新图片列表序号和名称"""
        # 清除并重新插入
        for item in self.image_tree.get_children():
            self.image_tree.delete(item)
        
        for i, img_path in enumerate(self.images, 1):
            # 使用自定义名称或默认文件名
            name = self.image_names[i-1] if i-1 < len(self.image_names) else os.path.basename(img_path)
            self.image_tree.insert("", tk.END, iid=str(i), values=(i, name))

    def on_close(self):
        """处理关闭窗口事件"""
        if messagebox.askyesno("确认关闭", "确定要关闭程序吗？"):
            self.root.destroy()


class ScaleDialog:
    """比例尺设置对话框 - 只设置实际长度数值"""
    
    def __init__(self, parent):
        self.result = False
        self.value = 0
        self.unit = "px"
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("设置参考长度")
        self.dialog.geometry("320x180")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # 居中显示
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() - 320) // 2
        y = (self.dialog.winfo_screenheight() - 180) // 2
        self.dialog.geometry(f"320x180+{x}+{y}")
        
        self.setup_ui()
        parent.wait_window(self.dialog)
    
    def setup_ui(self):
        """设置对话框UI"""
        main_frame = ttk.Frame(self.dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(main_frame, text="设置参考长度（全局）", font=("Microsoft YaHei", 10, "bold")).pack(pady=10)
        ttk.Label(main_frame, text="首次测量时将以此长度作为像素距离的参考", font=("Microsoft YaHei", 8), foreground="gray").pack()
        
        # 实际距离
        frame1 = ttk.Frame(main_frame)
        frame1.pack(fill=tk.X, pady=10)
        ttk.Label(frame1, text="参考长度:").pack(side=tk.LEFT)
        self.value_var = tk.StringVar(value="1")
        ttk.Entry(frame1, textvariable=self.value_var, width=15).pack(side=tk.LEFT, padx=5)
        
        # 单位
        self.unit_var = tk.StringVar(value="cm")
        unit_combo = ttk.Combobox(frame1, textvariable=self.unit_var, width=8, values=["px", "mm", "cm", "m", "km", "inch", "ft"])
        unit_combo.pack(side=tk.LEFT)
        
        # 按钮
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=15)
        ttk.Button(btn_frame, text="确定", command=self.on_ok).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="取消", command=self.on_cancel).pack(side=tk.LEFT, padx=10)
    
    def on_ok(self):
        """确定按钮"""
        try:
            self.value = float(self.value_var.get())
            self.unit = self.unit_var.get()
            
            if self.value <= 0:
                messagebox.showerror("错误", "数值必须大于0！")
                return
            
            self.result = True
            self.dialog.destroy()
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字！")
    
    def on_cancel(self):
        """取消按钮"""
        self.result = False
        self.dialog.destroy()


def main():
    """主函数"""
    root = tk.Tk()
    
    # 设置样式
    style = ttk.Style()
    style.theme_use('clam')
    
    app = ImageMeasurementApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()