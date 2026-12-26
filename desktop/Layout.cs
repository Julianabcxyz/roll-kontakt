using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace RollKontakt
{
    internal sealed partial class Workbench
    {
        int[] breaks;
        void PaintReadings(object sender, PaintEventArgs e)
        {
            if (breaks==null)return;
            using(var bg=new SolidBrush(Color.FromArgb(242,246,250)))e.Graphics.FillRectangle(bg,0,0,reading.Width,P(28));
            using(var pen=new Pen(Color.FromArgb(159,177,196)))
            {
                e.Graphics.DrawRectangle(pen,0,0,reading.Width-1,reading.Height-1);
                for(int i=1;i<4;i++)e.Graphics.DrawLine(pen,breaks[i],0,breaks[i],reading.Height);
            }
        }
        void Expand(Pane pane)
        {
            expanded=expanded==pane?null:pane;
            if(expanded==heat)map.StopSpin();
            Arrange();
            if(expanded!=null) expanded.Body.Focus();
        }
        void Place(Control c,int left,int y,int width,int height)
        {
            c.SetBounds(left,y,Math.Max(1,width),Math.Max(1,height));
        }
        void Arrange()
        {
            if(WindowState==FormWindowState.Minimized || ClientSize.Width<=0 || view==null)return;
            int gap=P(5),w=ClientSize.Width,h=ClientSize.Height,y=menu.Bottom, inset=P(8);
            int u=P(34),l=P(32),r=P(55),foot=P(27);
            SuspendLayout();
            Place(toolbar,0,y,w,u);y+=u;
            int sw=Math.Min(P(485),Math.Max(P(265),(int)(w*.30)));
            Place(studyText,inset,0,P(48),u); Place(studies,P(58),P(5),sw,P(24));
            int sx=sw+P(70), tools=w-P(328);
            Place(searchText,sx,0,P(46),u); Place(query,sx+P(45),P(6),tools-sx-P(79),P(23));
            Place(clear,tools-P(33),P(4),P(25),P(25));
            Place(check,tools,P(4),P(146),P(26));Place(save,tools+P(151),P(4),P(99),P(26));Place(help,tools+P(255),P(4),P(68),P(26));
            Place(comparison,0,y,w,l);y+=l;
            bool adjacent=view.Study.Adjacent;
            int x=gap;
            int[] widths=adjacent?new[]{165,118,194}:new[]{155,118,178};
            for(int k=0;k<3;k++) {int space=P(widths[k]); Place(modes[k],x,P(2),space,P(27));x+=space+P(2);}
            Place(paired,x+inset,0,P(128),l);
            Place(subtitle,x+P(144),0,w-x-P(154),l);
            Place(reading,gap,y,w-gap*2,r);y+=r+gap;
            int rw=reading.Width;
            breaks=new[]{0,Math.Max(P(212),(int)(rw*.23)),(int)(rw*.50),(int)(rw*.78),rw};
            Place(caption,inset,1,breaks[1]-P(70),P(26));Place(selected,inset,P(27),breaks[1]-P(12),P(26));
            Place(back,breaks[1]-P(56),P(2),P(25),P(24));Place(forward,breaks[1]-P(30),P(2),P(25),P(24));
            for(int i=1;i<=3;i++)
            {
                int start=breaks[i]+inset,span=breaks[i+1]-breaks[i]-inset*2;
                if (i<3){Place(i==1?textA:textB,start,0,P(52),P(28)); Place(i==1?a:b,start+P(51),P(3),span-P(51),P(22));}
                else Place(deltaTitle,start,0,span,P(28));
                Place(i==1?statA:i==2?statB:delta,start,P(28),span,P(25));
            }
            reading.Invalidate();
            Place(status,0,h-foot,w,foot); Place(warning,inset,0,P(458),foot);Place(context,P(467),0,w-P(577),foot);
            Place(details,w-P(101),1,P(96),foot-2);
            int content=h-foot-y-gap,table=Math.Min(P(308),Math.Max(P(142),Math.Min(content-P(310),(int)(h*.26))));
            int top=content-table-gap, left=(int)((w-3*gap)*.60),right=w-3*gap-left;
            int mat=Math.Min(top-gap-P(137),Math.Max(P(188),(int)((top-gap)*.53)));
            foreach(var panel in new[]{field,heat,plot,list,distribution})panel.Visible=expanded==null || expanded==panel;
            if(expanded==null)
            {
                Place(field,gap,y,left,top);Place(heat,left+gap*2,y,right,mat);Place(plot,left+gap*2,y+mat+gap,right,top-mat-gap);
                Place(list,gap,y+top+gap,left,table);Place(distribution,left+gap*2,y+top+gap,right,table);
            }
            else Place(expanded,gap,y,w-2*gap,content);
            ArrangeBars();
            if(expanded==null && genes.CurrentRow!=null && !genes.CurrentRow.Displayed && genes.IsHandleCreated)
                genes.FirstDisplayedScrollingRowIndex=Math.Max(0,genes.CurrentRow.Index-1);
            ResumeLayout(true);
        }
        void ArrangeBars()
        {
            int p=P(6),f=field.Bar.Width-p;
            bool mapped=view.Map!=null;
            foreach(var b0 in new[]{expand,reset,spin,zoomOut,zoomIn})
            {
                f-=P(27);Place(b0,f,P(2),P(26),P(24));
            }
            f-=P(5);
            for(int i=2;i>=0;i--)
            {
                color[i].Visible=mapped;
                if(!mapped)continue;
                int width=P(i==1?47:64); f-=width;Place(color[i],f,P(2),width,P(24));
            }
            Place(field.Title,p,0,f-2*p,field.Header);
            string caption=mapped?"Cellkarta   |   t-SNE 3D   ·   "+Formats.Count(view.Map.count)+" av "+Formats.Count(view.Map.total)+" celler":
                (view.Study.bulk?"Gener":"Genpar")+" i 3D   |   A, B och median ("+(view.Study.bulk?"log₂":"%")+")";
            field.Title.Text=mapped && f<P(327)?(f<P(235)?"Cellkarta   ·   "+Formats.Count(view.Map.count)+" celler":"Cellkarta   ·   "+Formats.Count(view.Map.count)+" av "+Formats.Count(view.Map.total)+" celler"):caption;
            tips.SetToolTip(field.Title,caption);
            Place(heat.Title,p,0,heat.Bar.Width-P(42),heat.Header); Place(expandMatrix,heat.Bar.Width-P(31),P(2),P(27),P(23));
            Place(plot.Title,p,0,plot.Bar.Width-p*2,plot.Header);
            Place(list.Title,p,0,list.Bar.Width-P(153),list.Header);Place(order,list.Bar.Width-P(142),P(3),P(137),P(22));
            Place(distribution.Title,p,0,distribution.Bar.Width-(range.Visible?P(88):P(12)),distribution.Header);
            Place(range,distribution.Bar.Width-P(78),P(2),P(74),P(24));
            if (view.Paired && view.Matrix.Count>0 && samples.RowCount>0)
            {
                int height=Math.Max(P(17),Math.Min(P(34),(samples.Height-samples.ColumnHeadersHeight-2)/samples.RowCount));
                foreach(DataGridViewRow row in samples.Rows)if(row.Height!=height)row.Height=height;
            }
        }
    }
}
