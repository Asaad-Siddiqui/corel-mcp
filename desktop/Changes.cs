using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace CorelMcp
{
    // Corel's DIVGDocumentEvents dispatch IDs. No application preferences or
    // event settings are changed. Do not call into Corel inside callbacks.
    [ComVisible(true),Guid("B05800C6-9AA4-44FD-9547-4F91EB757AC4"),InterfaceType(ComInterfaceType.InterfaceIsIDispatch)]
    public interface IDocumentChanges
    {
        [DispId(1)] void QueryClose(ref bool cancel);
        [DispId(2)] void QuerySave(ref bool cancel);
        [DispId(3)] void QueryPrint(ref bool cancel);
        [DispId(4)] void QueryExport(ref bool cancel);
        [DispId(5)] void Open();
        [DispId(6)] void Close();
        [DispId(7)] void BeforeSave(bool saveAs,string file);
        [DispId(8)] void AfterSave(bool saveAs,string file);
        [DispId(9)] void BeforePrint();
        [DispId(10)] void AfterPrint();
        [DispId(11)] void BeforeExport(string file,int filter,bool bitmap);
        [DispId(12)] void AfterExport(string file,int filter,bool bitmap);
        [DispId(13)] void LayerCreate(object layer);
        [DispId(14)] void LayerDelete(int count);
        [DispId(15)] void LayerActivate(object layer);
        [DispId(16)] void LayerChange(object layer);
        [DispId(17)] void PageCreate(object page);
        [DispId(18)] void PageDelete(int count);
        [DispId(19)] void PageActivate(object page);
        [DispId(20)] void PageChange(object page);
        [DispId(21)] void ShapeCreate(object shape);
        [DispId(22)] void ShapeDelete(int count);
        [DispId(23)] void ShapeMove(object shape);
        [DispId(24)] void ShapeTransform(object shape);
        [DispId(25)] void ShapeDistort(object shape);
        [DispId(26)] void ShapeChange(object shape,int scope);
        [DispId(27)] void SelectionChange();
    }

    [ComVisible(true),ClassInterface(ClassInterfaceType.None),ComDefaultInterface(typeof(IDocumentChanges))]
    public sealed class Changes : IDocumentChanges
    {
        int serial;
        internal int Version { get { return Volatile.Read(ref serial); } }
        void Changed() { Interlocked.Increment(ref serial); }
        public void QueryClose(ref bool cancel) {}
        public void QuerySave(ref bool cancel) {}
        public void QueryPrint(ref bool cancel) {}
        public void QueryExport(ref bool cancel) {}
        public void Open() {}
        public void Close() { Changed(); }
        public void BeforeSave(bool saveAs,string file) {}
        public void AfterSave(bool saveAs,string file) {}
        public void BeforePrint() {}
        public void AfterPrint() {}
        public void BeforeExport(string file,int filter,bool bitmap) {}
        public void AfterExport(string file,int filter,bool bitmap) {}
        public void LayerCreate(object layer) { Changed(); }
        public void LayerDelete(int count) { Changed(); }
        public void LayerActivate(object layer) { Changed(); }
        public void LayerChange(object layer) { Changed(); }
        public void PageCreate(object page) { Changed(); }
        public void PageDelete(int count) { Changed(); }
        public void PageActivate(object page) { Changed(); }
        public void PageChange(object page) { Changed(); }
        public void ShapeCreate(object shape) { Changed(); }
        public void ShapeDelete(int count) { Changed(); }
        public void ShapeMove(object shape) { Changed(); }
        public void ShapeTransform(object shape) { Changed(); }
        public void ShapeDistort(object shape) { Changed(); }
        public void ShapeChange(object shape,int scope) { Changed(); }
        public void SelectionChange() {}
    }
}
