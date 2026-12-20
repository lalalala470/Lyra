using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using Windows.Media.Ocr;
using Windows.Graphics.Imaging;
using Windows.Storage.Streams;

class SlideRead {
 static T Done<T>(Windows.Foundation.IAsyncOperation<T> op){while(op.Status==Windows.Foundation.AsyncStatus.Started)System.Threading.Thread.Sleep(5);return op.GetResults();}
 [MTAThread] static int Main(){
  try {
   var ocr=OcrEngine.TryCreateFromUserProfileLanguages();
   if(ocr==null)return 2;
   using(var src=new InMemoryRandomAccessStream()){
    using(var wr=new DataWriter(src)){
     wr.WriteBytes(Convert.FromBase64String(Console.ReadLine()));
     Done(wr.StoreAsync());wr.DetachStream();
    }
    src.Seek(0);
    var dec=Done(BitmapDecoder.CreateAsync(src));
    if(dec.PixelWidth>2100||dec.PixelHeight>2100)return 3;
    using(var bmp=Done(dec.GetSoftwareBitmapAsync(BitmapPixelFormat.Bgra8,BitmapAlphaMode.Ignore))){
     var result=Done(ocr.RecognizeAsync(bmp));
     var lines=new List<object>();
     foreach(var line in result.Lines.Take(80)){
      if(line.Words.Count==0)continue;
      var rect=line.Words[0].BoundingRect;
      var b=new StringBuilder(); double last=-1;
      foreach(var w in line.Words){
       var box=w.BoundingRect;
       if(b.Length>0&&box.X-last>Math.Max(1,box.Height*.12))b.Append(' ');
       b.Append(w.Text);last=box.X+box.Width;
      }
      lines.Add(new {text=b.ToString(),y=Math.Round((rect.Y+.5*rect.Height)/dec.PixelHeight,3)});
     }
     Console.OutputEncoding=new UTF8Encoding(false);
     Console.WriteLine(new JavaScriptSerializer().Serialize(lines));
    }
   }
   return 0;
  }catch(Exception){return 1;}
 }
}
