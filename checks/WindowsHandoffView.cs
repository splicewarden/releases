// Drive the release's WinForms window and its normal Compare folders button.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

class WindowsHandoffView {
    static IEnumerable<Control> Descendants(Control c) {
        foreach (Control child in c.Controls) {
            yield return child;
            foreach (Control nested in Descendants(child)) yield return nested;
        }
    }
    static void WaitFor(Func<bool> ready) {
        var until=DateTime.UtcNow.AddSeconds(45);
        while (!ready()) {
            if (DateTime.UtcNow>until) throw new Exception("Desktop check timed out.");
            Application.DoEvents(); Thread.Sleep(50);
        }
    }
    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        var dir=AppDomain.CurrentDomain.BaseDirectory;
        var assembly=Assembly.LoadFrom(Path.Combine(dir,"SpliceWarden.exe"));
        using(var form=(Form)Activator.CreateInstance(assembly.GetType("Workspace",true),true)) {
            form.Show(); Application.DoEvents();
            var controls=Descendants(form).ToList();
            var run=controls.OfType<Button>().Single(b=>b.Text=="Run check");
            WaitFor(()=>run.Enabled);
            controls.OfType<ComboBox>().Single().SelectedItem="Compare folders";
            var layout=controls.OfType<TableLayoutPanel>().Single();
            var edits=controls.OfType<TextBox>().Where(t=>t.Parent==layout && !t.Multiline && !t.UseSystemPasswordChar).OrderBy(t=>layout.GetRow(t)).ToArray();
            var output=controls.OfType<TextBox>().Single(t=>t.Multiline);
            var root=Directory.CreateDirectory(Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString())).FullName;
            try {
                for(int i=0;i<2;i++){
                    var folder=Directory.CreateDirectory(Path.Combine(root,"delivery "+i)).FullName;
                    File.WriteAllText(Path.Combine(folder,"Shot 01.mov"),"original");edits[i].Text=folder;
                }
                run.PerformClick(); WaitFor(()=>run.Enabled && output.Text.Contains("Verified 1"));
                File.WriteAllText(Path.Combine(edits[1].Text,"Shot 01.mov"),"different");
                run.PerformClick(); WaitFor(()=>run.Enabled && output.Text.Contains("differences"));
                Console.WriteLine("Changed-file desktop result: "+output.Text);
                Console.WriteLine("Changed filename visible: "+output.Text.Contains("Shot 01.mov"));
            } finally {form.Close();Directory.Delete(root,true);}
        }
    }
}
