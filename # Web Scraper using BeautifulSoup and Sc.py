# Web Scraper with GUI Dashboard
# This script provides a complete GUI interface for web scraping

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import requests
from bs4 import BeautifulSoup
import json
import csv
import time
import logging
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass
from typing import List, Dict, Any
import sys
import subprocess
import threading
import queue
import os
from datetime import datetime
# Optional imports with error handling
SCRAPY_AVAILABLE = False
PANDAS_AVAILABLE = False
MATPLOTLIB_AVAILABLE = False

try:
    import scrapy
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    SCRAPY_AVAILABLE = True
except ImportError:
    pass

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    pass

try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import seaborn as sns
    MATPLOTLIB_AVAILABLE = True
    plt.style.use('default')  # Use default style to avoid seaborn dependency issues
except ImportError:
    MATPLOTLIB_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ScrapedData:
    """Data structure to hold scraped information"""
    title: str
    url: str
    description: str
    metadata: Dict[str, Any]

class WebScraperGUI:
    """Main GUI application for web scraping"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Web Scraper Dashboard")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        # Data storage
        self.scraped_data = []
        self.scraping_progress = 0
        self.is_scraping = False
        
        # Queue for thread communication
        self.queue = queue.Queue()
        
        # Setup GUI
        self.setup_gui()
        self.setup_logging()
        
        # Start queue monitoring
        self.root.after(100, self.check_queue)
    
    def setup_gui(self):
        """Setup the main GUI interface"""
        # Create main notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Create tabs
        self.setup_scraper_tab()
        self.setup_results_tab()
        self.setup_analytics_tab()
        self.setup_settings_tab()
        
        # Status bar
        self.setup_status_bar()
    
    def setup_scraper_tab(self):
        """Setup the main scraping interface tab"""
        scraper_frame = ttk.Frame(self.notebook)
        self.notebook.add(scraper_frame, text="Scraper")
        
        # URL input section
        url_frame = ttk.LabelFrame(scraper_frame, text="Target Configuration", padding=10)
        url_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(url_frame, text="Website URL:").grid(row=0, column=0, sticky='w', padx=5)
        self.url_entry = ttk.Entry(url_frame, width=60)
        self.url_entry.grid(row=0, column=1, padx=5, pady=2)
        self.url_entry.insert(0, "http://quotes.toscrape.com")
        
        ttk.Label(url_frame, text="Scraper Type:").grid(row=1, column=0, sticky='w', padx=5)
        self.scraper_type = ttk.Combobox(url_frame, values=["Quotes", "News", "Generic"], state="readonly")
        self.scraper_type.grid(row=1, column=1, sticky='w', padx=5, pady=2)
        self.scraper_type.set("Quotes")
        
        ttk.Label(url_frame, text="Delay (seconds):").grid(row=2, column=0, sticky='w', padx=5)
        self.delay_var = tk.StringVar(value="1.0")
        delay_spinbox = ttk.Spinbox(url_frame, from_=0.1, to=10.0, increment=0.1, 
                                   textvariable=self.delay_var, width=10)
        delay_spinbox.grid(row=2, column=1, sticky='w', padx=5, pady=2)
        
        # Control buttons
        control_frame = ttk.Frame(scraper_frame)
        control_frame.pack(fill='x', padx=10, pady=5)
        
        self.start_btn = ttk.Button(control_frame, text="Start Scraping", 
                                   command=self.start_scraping, style='Accent.TButton')
        self.start_btn.pack(side='left', padx=5)
        
        self.stop_btn = ttk.Button(control_frame, text="Stop", 
                                  command=self.stop_scraping, state='disabled')
        self.stop_btn.pack(side='left', padx=5)
        
        self.clear_btn = ttk.Button(control_frame, text="Clear Results", 
                                   command=self.clear_results)
        self.clear_btn.pack(side='left', padx=5)
        
        # Progress section
        progress_frame = ttk.LabelFrame(scraper_frame, text="Progress", padding=10)
        progress_frame.pack(fill='x', padx=10, pady=5)
        
        self.progress_var = tk.StringVar(value="Ready to scrape...")
        ttk.Label(progress_frame, textvariable=self.progress_var).pack(anchor='w')
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode='indeterminate')
        self.progress_bar.pack(fill='x', pady=5)
        
        # Live results preview
        preview_frame = ttk.LabelFrame(scraper_frame, text="Live Preview", padding=10)
        preview_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview for live results
        columns = ('Title', 'URL', 'Description')
        self.preview_tree = ttk.Treeview(preview_frame, columns=columns, show='headings', height=10)
        
        for col in columns:
            self.preview_tree.heading(col, text=col)
            if col == 'Description':
                self.preview_tree.column(col, width=400)
            else:
                self.preview_tree.column(col, width=200)
        
        # Scrollbars for treeview
        v_scrollbar = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_tree.yview)
        h_scrollbar = ttk.Scrollbar(preview_frame, orient='horizontal', command=self.preview_tree.xview)
        self.preview_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        self.preview_tree.pack(side='left', fill='both', expand=True)
        v_scrollbar.pack(side='right', fill='y')
        h_scrollbar.pack(side='bottom', fill='x')
    
    def setup_results_tab(self):
        """Setup the results viewing tab"""
        results_frame = ttk.Frame(self.notebook)
        self.notebook.add(results_frame, text="Results")
        
        # Summary section
        summary_frame = ttk.LabelFrame(results_frame, text="Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=5)
        
        self.summary_text = tk.StringVar(value="No data scraped yet")
        ttk.Label(summary_frame, textvariable=self.summary_text, font=('Arial', 12, 'bold')).pack()
        
        # Export section
        export_frame = ttk.LabelFrame(results_frame, text="Export Data", padding=10)
        export_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(export_frame, text="Export to JSON", 
                  command=lambda: self.export_data('json')).pack(side='left', padx=5)
        ttk.Button(export_frame, text="Export to CSV", 
                  command=lambda: self.export_data('csv')).pack(side='left', padx=5)
        if PANDAS_AVAILABLE:
            ttk.Button(export_frame, text="Export to Excel", 
                      command=lambda: self.export_data('excel')).pack(side='left', padx=5)
        
        # Detailed results
        details_frame = ttk.LabelFrame(results_frame, text="Detailed Results", padding=10)
        details_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Results treeview with more columns
        result_columns = ('ID', 'Title', 'URL', 'Description', 'Author', 'Tags', 'Timestamp')
        self.results_tree = ttk.Treeview(details_frame, columns=result_columns, show='headings')
        
        for col in result_columns:
            self.results_tree.heading(col, text=col)
            if col == 'Description':
                self.results_tree.column(col, width=300)
            elif col == 'ID':
                self.results_tree.column(col, width=50)
            else:
                self.results_tree.column(col, width=150)
        
        # Scrollbars for results treeview
        results_v_scroll = ttk.Scrollbar(details_frame, orient='vertical', command=self.results_tree.yview)
        results_h_scroll = ttk.Scrollbar(details_frame, orient='horizontal', command=self.results_tree.xview)
        self.results_tree.configure(yscrollcommand=results_v_scroll.set, xscrollcommand=results_h_scroll.set)
        
        self.results_tree.pack(side='left', fill='both', expand=True)
        results_v_scroll.pack(side='right', fill='y')
        results_h_scroll.pack(side='bottom', fill='x')
    
    def setup_analytics_tab(self):
        """Setup the analytics and visualization tab"""
        analytics_frame = ttk.Frame(self.notebook)
        self.notebook.add(analytics_frame, text="Analytics")
        
        if not MATPLOTLIB_AVAILABLE:
            # Create a message frame when matplotlib is not available
            message_frame = ttk.Frame(analytics_frame)
            message_frame.pack(expand=True, fill='both', padx=20, pady=20)
            
            ttk.Label(message_frame, text="📊 Analytics Dashboard", 
                     font=('Arial', 16, 'bold')).pack(pady=10)
            
            ttk.Label(message_frame, text="Matplotlib is not installed. Analytics features are disabled.",
                     font=('Arial', 12)).pack(pady=5)
            
            ttk.Label(message_frame, text="To enable analytics, install matplotlib:",
                     font=('Arial', 10)).pack(pady=5)
            
            code_frame = ttk.Frame(message_frame)
            code_frame.pack(pady=10)
            
            code_text = tk.Text(code_frame, height=2, width=50, font=('Consolas', 10))
            code_text.pack()
            code_text.insert('1.0', 'pip install matplotlib seaborn')
            code_text.config(state='disabled', bg='#f0f0f0')
            
            ttk.Button(message_frame, text="Install Matplotlib", 
                      command=self.install_matplotlib).pack(pady=10)
            
            # Basic text-based analytics
            self.setup_basic_analytics(analytics_frame)
            return
        
        # Analytics controls
        controls_frame = ttk.LabelFrame(analytics_frame, text="Visualization Controls", padding=10)
        controls_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(controls_frame, text="Generate Charts", 
                  command=self.generate_analytics).pack(side='left', padx=5)
        ttk.Button(controls_frame, text="Save Charts", 
                  command=self.save_charts).pack(side='left', padx=5)
        
        # Chart area
        self.chart_frame = ttk.Frame(analytics_frame)
        self.chart_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Initialize matplotlib figure
        self.fig, ((self.ax1, self.ax2), (self.ax3, self.ax4)) = plt.subplots(2, 2, figsize=(12, 8))
        self.fig.suptitle('Web Scraping Analytics Dashboard')
        
        # Create canvas for matplotlib
        self.canvas = FigureCanvasTkAgg(self.fig, self.chart_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def setup_basic_analytics(self, parent_frame):
        """Setup basic text-based analytics when matplotlib is not available"""
        basic_frame = ttk.LabelFrame(parent_frame, text="Basic Analytics", padding=10)
        basic_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Text widget for basic analytics
        self.analytics_text = scrolledtext.ScrolledText(basic_frame, height=20, width=80, 
                                                       font=('Consolas', 10))
        self.analytics_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Refresh button for basic analytics
        ttk.Button(basic_frame, text="Refresh Analytics", 
                  command=self.update_basic_analytics).pack(pady=5)
    
    def install_matplotlib(self):
        """Install matplotlib from the GUI"""
        if messagebox.askyesno("Install", "Install matplotlib and seaborn for analytics?"):
            try:
                import subprocess
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'matplotlib', 'seaborn'])
                messagebox.showinfo("Success", "Matplotlib installed! Please restart the application.")
            except subprocess.CalledProcessError as e:
                messagebox.showerror("Error", f"Installation failed: {str(e)}")
    
    def update_basic_analytics(self):
        """Update basic text-based analytics"""
        if not self.scraped_data:
            self.analytics_text.delete(1.0, tk.END)
            self.analytics_text.insert(tk.END, "No data available for analysis.\n")
            return
        
        analytics_report = self.generate_text_analytics()
        self.analytics_text.delete(1.0, tk.END)
        self.analytics_text.insert(tk.END, analytics_report)
    
    def generate_text_analytics(self):
        """Generate text-based analytics report"""
        if not self.scraped_data:
            return "No data available.\n"
        
        report = "WEB SCRAPING ANALYTICS REPORT\n"
        report += "=" * 50 + "\n\n"
        
        # Basic statistics
        total_items = len(self.scraped_data)
        report += f"📊 BASIC STATISTICS:\n"
        report += f"   Total Items Scraped: {total_items}\n"
        
        # Description statistics
        desc_lengths = [len(item.description) for item in self.scraped_data]
        if desc_lengths:
            avg_length = sum(desc_lengths) / len(desc_lengths)
            min_length = min(desc_lengths)
            max_length = max(desc_lengths)
            
            report += f"   Average Description Length: {avg_length:.1f} characters\n"
            report += f"   Shortest Description: {min_length} characters\n"
            report += f"   Longest Description: {max_length} characters\n"
        
        report += "\n"
        
        # Author analysis
        authors = [item.metadata.get('author', 'Unknown') for item in self.scraped_data]
        author_counts = {}
        for author in authors:
            author_counts[author] = author_counts.get(author, 0) + 1
        
        if author_counts:
            report += f"👥 AUTHOR ANALYSIS:\n"
            report += f"   Unique Authors: {len(author_counts)}\n"
            
            sorted_authors = sorted(author_counts.items(), key=lambda x: x[1], reverse=True)
            report += f"   Top 10 Authors:\n"
            for i, (author, count) in enumerate(sorted_authors[:10], 1):
                report += f"      {i:2d}. {author}: {count} items\n"
        
        report += "\n"
        
        # Tag analysis
        all_tags = []
        for item in self.scraped_data:
            tags = item.metadata.get('tags', [])
            all_tags.extend(tags)
        
        if all_tags:
            tag_counts = {}
            for tag in all_tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
            
            report += f"🏷️  TAG ANALYSIS:\n"
            report += f"   Total Tags: {len(all_tags)}\n"
            report += f"   Unique Tags: {len(tag_counts)}\n"
            
            sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
            report += f"   Most Common Tags:\n"
            for i, (tag, count) in enumerate(sorted_tags[:15], 1):
                report += f"      {i:2d}. {tag}: {count} occurrences\n"
        
        report += "\n"
        
        # Page distribution
        pages = [item.metadata.get('page', 1) for item in self.scraped_data]
        page_counts = {}
        for page in pages:
            page_counts[page] = page_counts.get(page, 0) + 1
        
        if len(page_counts) > 1:
            report += f"📄 PAGE DISTRIBUTION:\n"
            sorted_pages = sorted(page_counts.items())
            for page, count in sorted_pages:
                report += f"   Page {page}: {count} items\n"
        
        report += "\n"
        report += f"Report generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        return report
    
    def setup_settings_tab(self):
        """Setup the settings and configuration tab"""
        settings_frame = ttk.Frame(self.notebook)
        self.notebook.add(settings_frame, text="Settings")
        
        # Package status
        status_frame = ttk.LabelFrame(settings_frame, text="Package Status", padding=10)
        status_frame.pack(fill='x', padx=10, pady=5)
        
        packages = [
            ("requests & beautifulsoup4", "✅ Available"),
            ("scrapy", "✅ Available" if SCRAPY_AVAILABLE else "❌ Not installed"),
            ("pandas", "✅ Available" if PANDAS_AVAILABLE else "❌ Not installed"),
            ("matplotlib", "✅ Available" if MATPLOTLIB_AVAILABLE else "❌ Not installed")
        ]
        
        for i, (package, status) in enumerate(packages):
            ttk.Label(status_frame, text=f"{package}: {status}").grid(row=i, column=0, sticky='w', pady=2)
        
        # Installation section
        install_frame = ttk.LabelFrame(settings_frame, text="Install Missing Packages", padding=10)
        install_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(install_frame, text="Install All Missing", 
                  command=self.install_packages).pack(pady=5)
        
        # Configuration
        config_frame = ttk.LabelFrame(settings_frame, text="Configuration", padding=10)
        config_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(config_frame, text="User Agent:").grid(row=0, column=0, sticky='w', padx=5)
        self.user_agent_entry = ttk.Entry(config_frame, width=80)
        self.user_agent_entry.grid(row=0, column=1, padx=5, pady=2)
        self.user_agent_entry.insert(0, "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        ttk.Label(config_frame, text="Timeout (seconds):").grid(row=1, column=0, sticky='w', padx=5)
        self.timeout_var = tk.StringVar(value="10")
        timeout_spinbox = ttk.Spinbox(config_frame, from_=5, to=60, textvariable=self.timeout_var, width=10)
        timeout_spinbox.grid(row=1, column=1, sticky='w', padx=5, pady=2)
    
    def setup_status_bar(self):
        """Setup the status bar at the bottom"""
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill='x', side='bottom')
        
        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(status_frame, textvariable=self.status_var, relief='sunken')
        status_label.pack(side='left', fill='x', expand=True, padx=5, pady=2)
        
        # Data count
        self.data_count_var = tk.StringVar(value="Items: 0")
        count_label = ttk.Label(status_frame, textvariable=self.data_count_var, relief='sunken')
        count_label.pack(side='right', padx=5, pady=2)
    
    def setup_logging(self):
        """Setup logging to display in GUI"""
        self.log_handler = GUILogHandler(self.queue)
        logger.addHandler(self.log_handler)
    
    def check_queue(self):
        """Check queue for updates from background threads"""
        try:
            while True:
                message = self.queue.get_nowait()
                if message['type'] == 'log':
                    self.status_var.set(message['data'])
                elif message['type'] == 'progress':
                    self.progress_var.set(message['data'])
                elif message['type'] == 'data':
                    self.add_scraped_item(message['data'])
                elif message['type'] == 'complete':
                    self.scraping_complete()
        except queue.Empty:
            pass
        
        self.root.after(100, self.check_queue)
    
    def start_scraping(self):
        """Start the scraping process"""
        if self.is_scraping:
            return
        
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a URL")
            return
        
        self.is_scraping = True
        self.start_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.progress_bar.start()
        
        # Start scraping in background thread
        thread = threading.Thread(target=self.scraping_worker, args=(url,))
        thread.daemon = True
        thread.start()
    
    def scraping_worker(self, url):
        """Background worker for scraping"""
        try:
            scraper_type = self.scraper_type.get()
            delay = float(self.delay_var.get())
            
            scraper = BeautifulSoupScraper(url, delay, self.queue)
            
            if scraper_type == "Quotes":
                scraper.scrape_quotes_toscrape()
            elif scraper_type == "News":
                scraper.scrape_news_website(url)
            else:
                scraper.scrape_generic_website(url)
                
        except Exception as e:
            self.queue.put({'type': 'log', 'data': f"Scraping error: {str(e)}"})
        finally:
            self.queue.put({'type': 'complete', 'data': None})
    
    def stop_scraping(self):
        """Stop the scraping process"""
        self.is_scraping = False
        self.scraping_complete()
    
    def scraping_complete(self):
        """Handle scraping completion"""
        self.is_scraping = False
        self.start_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        self.progress_bar.stop()
        self.progress_var.set("Scraping completed")
        self.update_summary()
    
    def add_scraped_item(self, item):
        """Add a scraped item to the GUI"""
        self.scraped_data.append(item)
        
        # Add to preview tree
        preview_values = (
            item.title[:50] + "..." if len(item.title) > 50 else item.title,
            item.url[:50] + "..." if len(item.url) > 50 else item.url,
            item.description[:100] + "..." if len(item.description) > 100 else item.description
        )
        self.preview_tree.insert('', 'end', values=preview_values)
        
        # Add to results tree
        result_values = (
            len(self.scraped_data),
            item.title,
            item.url,
            item.description[:50] + "..." if len(item.description) > 50 else item.description,
            item.metadata.get('author', 'N/A'),
            ', '.join(item.metadata.get('tags', [])) if item.metadata.get('tags') else 'N/A',
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        self.results_tree.insert('', 'end', values=result_values)
        
        # Update counters
        self.data_count_var.set(f"Items: {len(self.scraped_data)}")
        
        # Auto-scroll to bottom
        self.preview_tree.see(self.preview_tree.get_children()[-1])
        self.results_tree.see(self.results_tree.get_children()[-1])
    
    def clear_results(self):
        """Clear all scraped results"""
        self.scraped_data.clear()
        
        # Clear treeviews
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        
        self.data_count_var.set("Items: 0")
        self.update_summary()
    
    def update_summary(self):
        """Update the results summary"""
        if not self.scraped_data:
            self.summary_text.set("No data scraped yet")
            return
        
        total_items = len(self.scraped_data)
        unique_authors = len(set(item.metadata.get('author', 'Unknown') for item in self.scraped_data))
        avg_desc_length = sum(len(item.description) for item in self.scraped_data) / total_items
        
        summary = f"Total Items: {total_items} | Unique Authors: {unique_authors} | Avg Description Length: {avg_desc_length:.1f} chars"
        self.summary_text.set(summary)
    
    def export_data(self, format_type):
        """Export scraped data in specified format"""
        if not self.scraped_data:
            messagebox.showwarning("Warning", "No data to export")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if format_type == 'json':
            filename = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json")],
                initialname=f"scraped_data_{timestamp}.json"
            )
            if filename:
                self.save_to_json(filename)
        
        elif format_type == 'csv':
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                initialname=f"scraped_data_{timestamp}.csv"
            )
            if filename:
                self.save_to_csv(filename)
        
        elif format_type == 'excel' and PANDAS_AVAILABLE:
            filename = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")],
                initialname=f"scraped_data_{timestamp}.xlsx"
            )
            if filename:
                self.save_to_excel(filename)
    
    def save_to_json(self, filename):
        """Save data to JSON file"""
        try:
            data_dicts = []
            for item in self.scraped_data:
                data_dicts.append({
                    'title': item.title,
                    'url': item.url,
                    'description': item.description,
                    'metadata': item.metadata
                })
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data_dicts, f, indent=2, ensure_ascii=False)
            
            messagebox.showinfo("Success", f"Data exported to {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def save_to_csv(self, filename):
        """Save data to CSV file"""
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['title', 'url', 'description', 'author', 'tags', 'metadata']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for item in self.scraped_data:
                    writer.writerow({
                        'title': item.title,
                        'url': item.url,
                        'description': item.description,
                        'author': item.metadata.get('author', ''),
                        'tags': ', '.join(item.metadata.get('tags', [])),
                        'metadata': json.dumps(item.metadata)
                    })
            
            messagebox.showinfo("Success", f"Data exported to {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def save_to_excel(self, filename):
        """Save data to Excel file"""
        try:
            df_data = []
            for item in self.scraped_data:
                row = {
                    'title': item.title,
                    'url': item.url,
                    'description': item.description,
                }
                # Flatten metadata
                for key, value in item.metadata.items():
                    if isinstance(value, (str, int, float, bool)):
                        row[f'meta_{key}'] = value
                    else:
                        row[f'meta_{key}'] = str(value)
                
                df_data.append(row)
            
            df = pd.DataFrame(df_data)
            df.to_excel(filename, index=False)
            messagebox.showinfo("Success", f"Data exported to {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def generate_analytics(self):
        """Generate analytics charts"""
        if not MATPLOTLIB_AVAILABLE:
            # Use text-based analytics instead
            self.update_basic_analytics()
            return
            
        if not self.scraped_data:
            messagebox.showwarning("Warning", "No data available for analysis")
            return
        
        # Clear previous plots
        for ax in [self.ax1, self.ax2, self.ax3, self.ax4]:
            ax.clear()
        
        # Chart 1: Items per author
        authors = [item.metadata.get('author', 'Unknown') for item in self.scraped_data]
        author_counts = {}
        for author in authors:
            author_counts[author] = author_counts.get(author, 0) + 1
        
        if author_counts:
            top_authors = dict(sorted(author_counts.items(), key=lambda x: x[1], reverse=True)[:10])
            self.ax1.bar(range(len(top_authors)), list(top_authors.values()))
            self.ax1.set_xticks(range(len(top_authors)))
            self.ax1.set_xticklabels(list(top_authors.keys()), rotation=45, ha='right')
            self.ax1.set_title('Top Authors')
            self.ax1.set_ylabel('Number of Items')
        
        # Chart 2: Description length distribution
        desc_lengths = [len(item.description) for item in self.scraped_data]
        if desc_lengths:
            self.ax2.hist(desc_lengths, bins=20, alpha=0.7)
            self.ax2.set_title('Description Length Distribution')
            self.ax2.set_xlabel('Description Length (characters)')
            self.ax2.set_ylabel('Frequency')
        
        # Chart 3: Tag frequency (if available)
        all_tags = []
        for item in self.scraped_data:
            tags = item.metadata.get('tags', [])
            all_tags.extend(tags)
        
        if all_tags:
            tag_counts = {}
            for tag in all_tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
            
            top_tags = dict(sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:10])
            self.ax3.bar(range(len(top_tags)), list(top_tags.values()))
            self.ax3.set_xticks(range(len(top_tags)))
            self.ax3.set_xticklabels(list(top_tags.keys()), rotation=45, ha='right')
            self.ax3.set_title('Most Common Tags')
            self.ax3.set_ylabel('Frequency')
        
        # Chart 4: Scraping timeline (items per page/batch)
        pages = [item.metadata.get('page', 1) for item in self.scraped_data]
        page_counts = {}
        for page in pages:
            page_counts[page] = page_counts.get(page, 0) + 1
        
        if page_counts:
            sorted_pages = sorted(page_counts.items())
            self.ax4.plot([p[0] for p in sorted_pages], [p[1] for p in sorted_pages], marker='o')
            self.ax4.set_title('Items per Page')
            self.ax4.set_xlabel('Page Number')
            self.ax4.set_ylabel('Number of Items')
        
        plt.tight_layout()
        self.canvas.draw()
    
    def save_charts(self):
        """Save analytics charts to file"""
        if not MATPLOTLIB_AVAILABLE:
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("PDF files", "*.pdf")],
            initialname=f"analytics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        )
        if filename:
            self.fig.savefig(filename, dpi=300, bbox_inches='tight')
            messagebox.showinfo("Success", f"Charts saved to {filename}")
    
    def install_packages(self):
        """Install missing packages"""
        packages = []
        if not SCRAPY_AVAILABLE:
            packages.append('scrapy')
        if not PANDAS_AVAILABLE:
            packages.extend(['pandas', 'openpyxl'])
        if not MATPLOTLIB_AVAILABLE:
            packages.extend(['matplotlib', 'seaborn'])
        
        if not packages:
            messagebox.showinfo("Info", "All packages are already installed!")
            return
        
        if messagebox.askyesno("Install Packages", f"Install the following packages?\n{', '.join(packages)}"):
            try:
                subprocess.check_call([sys.executable, '-m', 'pip', 'install'] + packages)
                messagebox.showinfo("Success", "Packages installed successfully! Please restart the application.")
            except subprocess.CalledProcessError as e:
                messagebox.showerror("Error", f"Failed to install packages: {str(e)}")

class BeautifulSoupScraper:
    """Web scraper using BeautifulSoup and requests with GUI integration"""
    
    def __init__(self, base_url: str, delay: float = 1.0, gui_queue=None):
        self.base_url = base_url
        self.delay = delay
        self.gui_queue = gui_queue
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def log_message(self, message):
        """Send log message to GUI"""
        if self.gui_queue:
            self.gui_queue.put({'type': 'log', 'data': message})
        logger.info(message)
    
    def send_progress(self, message):
        """Send progress update to GUI"""
        if self.gui_queue:
            self.gui_queue.put({'type': 'progress', 'data': message})
    
    def send_data(self, data):
        """Send scraped data to GUI"""
        if self.gui_queue:
            self.gui_queue.put({'type': 'data', 'data': data})
    
    def get_page(self, url: str) -> BeautifulSoup:
        """Fetch and parse a web page"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except requests.RequestException as e:
            self.log_message(f"Error fetching {url}: {e}")
            return None
    
    def scrape_quotes_toscrape(self):
        """Example: Scrape quotes from quotes.toscrape.com"""
        self.log_message("Starting to scrape quotes.toscrape.com")
        
        page_num = 1
        total_quotes = 0
        
        while True:
            url = f"http://quotes.toscrape.com/page/{page_num}/"
            self.send_progress(f"Scraping page {page_num}...")
            
            soup = self.get_page(url)
            if not soup:
                break
            
            quotes = soup.find_all('div', class_='quote')
            if not quotes:
                self.log_message("No more quotes found")
                break
            
            for quote in quotes:
                text = quote.find('span', class_='text').get_text(strip=True)
                author = quote.find('small', class_='author').get_text(strip=True)
                tags = [tag.get_text(strip=True) for tag in quote.find_all('a', class_='tag')]
                
                data = ScrapedData(
                    title=f"Quote by {author}",
                    url=url,
                    description=text,
                    metadata={
                        'author': author,
                        'tags': tags,
                        'page': page_num
                    }
                )
                self.send_data(data)
                total_quotes += 1
            
            self.log_message(f"Scraped {len(quotes)} quotes from page {page_num}")
            self.send_progress(f"Total quotes scraped: {total_quotes}")
            
            page_num += 1
            time.sleep(self.delay)
    
    def scrape_news_website(self, url: str):
        """Generic news website scraper"""
        self.log_message(f"Scraping news from: {url}")
        self.send_progress("Loading news website...")
        
        soup = self.get_page(url)
        if not soup:
            return
        
        # Common selectors for news articles
        article_selectors = [
            'article',
            '.article',
            '.news-item',
            '.post',
            '[class*="article"]',
            '[class*="story"]',
            'tr.athing'  # For Hacker News
        ]
        
        articles = []
        for selector in article_selectors:
            articles = soup.select(selector)
            if articles:
                self.log_message(f"Found {len(articles)} articles using selector: {selector}")
                break
        
        if not articles:
            self.log_message("No articles found with standard selectors")
            return
        
        scraped_count = 0
        for i, article in enumerate(articles[:20]):  # Limit to first 20 articles
            self.send_progress(f"Processing article {i+1}/{min(20, len(articles))}...")
            
            # Try different approaches for title
            title_elem = article.find(['h1', 'h2', 'h3']) or article.select_one('.titleline a') or article.find('a')
            title = title_elem.get_text(strip=True) if title_elem else "No title"
            
            # Try to find article link
            link_elem = article.find('a') or article.select_one('.titleline a')
            if link_elem and link_elem.get('href'):
                link = urljoin(url, link_elem['href'])
            else:
                link = url
            
            # Try to find description
            desc_elem = article.find(['p', '.summary', '.excerpt', '.description'])
            description = desc_elem.get_text(strip=True) if desc_elem else title
            
            if title and title != "No title":
                data = ScrapedData(
                    title=title,
                    url=link,
                    description=description[:500] + "..." if len(description) > 500 else description,
                    metadata={
                        'scraped_from': url,
                        'timestamp': time.time(),
                        'article_index': i + 1
                    }
                )
                self.send_data(data)
                scraped_count += 1
            
            time.sleep(self.delay * 0.5)  # Shorter delay for news articles
        
        self.log_message(f"Successfully scraped {scraped_count} news articles")
    
    def scrape_generic_website(self, url: str):
        """Generic website scraper"""
        self.log_message(f"Scraping generic content from: {url}")
        self.send_progress("Analyzing website structure...")
        
        soup = self.get_page(url)
        if not soup:
            return
        
        # Find all text content
        text_elements = soup.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'div', 'span'])
        
        scraped_count = 0
        for i, element in enumerate(text_elements[:50]):  # Limit to 50 elements
            text = element.get_text(strip=True)
            if len(text) > 20:  # Only process meaningful text
                self.send_progress(f"Processing element {i+1}/{min(50, len(text_elements))}...")
                
                data = ScrapedData(
                    title=f"{element.name.upper()}: {text[:50]}...",
                    url=url,
                    description=text,
                    metadata={
                        'element_type': element.name,
                        'element_index': i,
                        'scraped_from': url
                    }
                )
                self.send_data(data)
                scraped_count += 1
                
                time.sleep(self.delay * 0.2)
        
        self.log_message(f"Scraped {scraped_count} text elements from website")

class GUILogHandler(logging.Handler):
    """Custom logging handler to send logs to GUI"""
    
    def __init__(self, gui_queue):
        super().__init__()
        self.gui_queue = gui_queue
    
    def emit(self, record):
        msg = self.format(record)
        self.gui_queue.put({'type': 'log', 'data': msg})

def main():
    """Main function to start the GUI application"""
    root = tk.Tk()
    
    # Set application style
    style = ttk.Style()
    if 'winnative' in style.theme_names():
        style.theme_use('winnative')
    elif 'clam' in style.theme_names():
        style.theme_use('clam')
    
    # Create the main application
    app = WebScraperGUI(root)
    
    # Start the GUI
    root.mainloop()

if __name__ == "__main__":
    # Check basic requirements
    missing_packages = []
    
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError as e:
        missing_packages.extend(['requests', 'beautifulsoup4', 'lxml'])
    
    if missing_packages:
        print("❌ Missing required packages!")
        print(f"Please install: pip install {' '.join(missing_packages)}")
        sys.exit(1)
    
    print("🚀 Starting Web Scraper GUI...")
    print("📦 Package Status:")
    print(f"   ✅ requests, beautifulsoup4")
    print(f"   {'✅' if SCRAPY_AVAILABLE else '⚠️ '} scrapy {'(available)' if SCRAPY_AVAILABLE else '(optional)'}")
    print(f"   {'✅' if PANDAS_AVAILABLE else '⚠️ '} pandas {'(available)' if PANDAS_AVAILABLE else '(optional)'}")
    print(f"   {'✅' if MATPLOTLIB_AVAILABLE else '⚠️ '} matplotlib {'(available)' if MATPLOTLIB_AVAILABLE else '(optional)'}")
    print()
    
    main()